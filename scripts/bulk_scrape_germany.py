import sys
import os
import csv
import time
import signal
import logging

# Add backend to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'backend'))

from sqlmodel import Session, create_engine, select, SQLModel
from app.models import Tile, TargetArea, AreaStatus, TileStatus, Batch, BatchStatus
from app.services.generator import GeneratorService

# Setup Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("bulk_scraper")

# Config
DB_URL = "sqlite:///backend/database.db"
# Updated to new CSV file
CSV_FILE = os.path.join(os.path.dirname(__file__), "de_tiles_bbox_only.csv")
PAUSE_FILE = os.path.join(os.path.dirname(__file__), "pause.lock")
AREA_NAME = "Germany Bulk Scrape"

engine = create_engine(DB_URL)

run_flag = True

def signal_handler(sig, frame):
    global run_flag
    logger.info("STOP signal received. Finishing current batch and exiting...")
    run_flag = False

signal.signal(signal.SIGINT, signal_handler)

def mark_tile_as_scraped(tile_id):
    """Update the CSV to mark a tile as scraped=True"""
    if not os.path.exists(CSV_FILE): return
    
    # We need to read all, update one, write all.
    # CSV is ~1500 lines, so this is fast enough.
    rows = []
    updated = False
    
    try:
        with open(CSV_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames
            for row in reader:
                if str(row.get('id')) == str(tile_id):
                    row['scraped'] = 'True'
                    updated = True
                rows.append(row)
        
        if updated:
            with open(CSV_FILE, 'w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            logger.info(f"Updated CSV: Marked tile {tile_id} as scraped.")
    except Exception as e:
        logger.error(f"Failed to update CSV for tile {tile_id}: {e}")

def load_tiles_from_csv():
    tiles = []
    if not os.path.exists(CSV_FILE):
        logger.error(f"CSV file not found: {CSV_FILE}")
        return []
    
    with open(CSV_FILE, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                # Skip if already marked scraped in CSV
                is_scraped = str(row.get('scraped', 'False')).lower() == 'true'
                if is_scraped:
                    continue
                
                # We expect 'id' to be present now (added by prep script)
                tid = int(row['id']) if 'id' in row and row['id'] else None
                
                if tid is None:
                    # Fallback if prep script wasn't run or failed?
                    # But we should rely on it.
                    pass 

                tiles.append({
                    "id": tid,
                    "min_lat": float(row['min_lat']),
                    "min_lon": float(row['min_lon']),
                    "max_lat": float(row['max_lat']),
                    "max_lon": float(row['max_lon'])
                })
            except ValueError:
                logger.warning(f"Skipping invalid row: {row}")
    return tiles

def get_or_create_area(session: Session, bbox: dict = None) -> TargetArea:
    area = session.exec(select(TargetArea).where(TargetArea.name == AREA_NAME)).first()
    if not area:
        logger.info(f"Creating area '{AREA_NAME}'...")
        # Default to 0 if no bbox provided (e.g. empty CSV)
        if not bbox:
            bbox = {"min_lat": 0.0, "min_lon": 0.0, "max_lat": 0.0, "max_lon": 0.0}
            
        area = TargetArea(
            name=AREA_NAME, 
            status=AreaStatus.processing,
            min_lat=bbox["min_lat"],
            min_lon=bbox["min_lon"],
            max_lat=bbox["max_lat"],
            max_lon=bbox["max_lon"]
        )
        session.add(area)
        session.commit()
        session.refresh(area)
    return area

def sync_tiles(session: Session, area_id: int, tiles_data: list):
    """
    Sync tiles from CSV to DB.
    Only adds tiles that don't exist in DB.
    Uses 'id' from CSV as Tile.id.
    """
    if not tiles_data:
        logger.info("No tiles provided to sync.")
        return

    logger.info(f"Syncing {len(tiles_data)} pending tiles to DB...")
    
    existing_ids = session.exec(select(Tile.id).where(Tile.area_id == area_id)).all()
    existing_set = set(existing_ids)
    
    new_tiles = []
    for t_data in tiles_data:
        tid = t_data['id']
        
        # If scraper was run before, tile might be in DB.
        if tid in existing_set:
            continue
            
        tile = Tile(
            id=tid, # Explicit ID from CSV
            area_id=area_id,
            min_lat=t_data['min_lat'],
            min_lon=t_data['min_lon'],
            max_lat=t_data['max_lat'],
            max_lon=t_data['max_lon'],
            status=TileStatus.new
        )
        new_tiles.append(tile)
    
    if new_tiles:
        logger.info(f"Adding {len(new_tiles)} new tiles...")
        session.add_all(new_tiles)
        session.commit()
    else:
        logger.info("No new tiles to add (all match existing IDs).")

def main():
    # Ensure tables exist (database.db might be fresh)
    SQLModel.metadata.create_all(engine)

    # 1. Load pending tiles from CSV FIRST to get bounds
    tiles_data = load_tiles_from_csv()
    logger.info(f"Loaded {len(tiles_data)} tiles from CSV (excluding scraped=True).")

    # Calculate global bbox for Area creation
    bbox = None
    if tiles_data:
        lats = [t['min_lat'] for t in tiles_data] + [t['max_lat'] for t in tiles_data]
        lons = [t['min_lon'] for t in tiles_data] + [t['max_lon'] for t in tiles_data]
        bbox = {
            "min_lat": min(lats),
            "max_lat": max(lats),
            "min_lon": min(lons),
            "max_lon": max(lons)
        }
    else:
        # Fallback if CSV is empty or all scraped, but we need to create area maybe?
        # If all scraped, tiles_data is empty.
        # But maybe we want the bounds from the file anyway?
        # For now, default to 0.0 or a rough Germany box if needed.
        bbox = {"min_lat": 47.0, "max_lat": 55.0, "min_lon": 5.0, "max_lon": 15.0}

    with Session(engine) as session:
        area = get_or_create_area(session, bbox)
        area_id = area.id
        
        if not tiles_data:
            logger.info("No tiles to process! (All marked scraped or file empty)")
            return

        # 2. Sync them to DB
        sync_tiles(session, area_id, tiles_data)
        
        # 3. Process loop
        # We assume tiles_data contains the order we want (ascending ID usually).
        csv_ids = [t['id'] for t in tiles_data]
        
        for tid in csv_ids:
            if not run_flag:
                break
                
            # Check pause
            while os.path.exists(PAUSE_FILE):
                logger.info("Paused. Waiting for remove 'pause.lock'...")
                time.sleep(5)
                if not run_flag: break

            # Get Tile from DB
            tile = session.get(Tile, tid)
            if not tile:
                logger.warning(f"Tile {tid} not found in DB! Skipping.")
                continue
            
            # Double check status logic
            if tile.status == TileStatus.scraped:
                logger.info(f"Tile {tid} already completed in DB. updating CSV and skipping.")
                mark_tile_as_scraped(tid)
                continue
            
            # Start
            logger.info(f"Processing Tile {tid} (Lat: {tile.min_lat}, Lon: {tile.min_lon})...")
            
            service = GeneratorService(session)
            try:
                # MARK PROCESSING
                tile.status = TileStatus.in_progress
                session.add(tile)
                session.commit()

                # CREATE BATCH
                # We reuse the same scraper logic. 
                # Note: GeneratorService.create_batch now takes optional 'id' but we let it auto-increment batch ID.
                # The Tile ID is fixed.
                batch = service.create_batch(tile.id)
                
                # RUN BATCH
                # This performs the heavy work (OSM fetch, filtering <1000sqm, etc)
                service.run_batch(batch.id)
                
                # MARK COMPLETED
                # Re-fetch tile to be safe
                session.refresh(tile)
                tile.status = TileStatus.scraped
                session.add(tile)
                session.commit()
                
                logger.info(f"Tile {tid} DONE.")
                
                # UPDATE CSV
                mark_tile_as_scraped(tid)
                
            except Exception as e:
                logger.error(f"Error processing tile {tid}: {e}")
                tile.status = TileStatus.failed
                session.add(tile)
                session.commit()
            
            # Small delay to keep logs readable and system stable
            time.sleep(1)

if __name__ == "__main__":
    main()
