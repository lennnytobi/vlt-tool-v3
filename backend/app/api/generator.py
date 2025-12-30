from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlmodel import Session, select, delete
from typing import List, Optional, Tuple
from datetime import datetime
from app.database import get_session
from app.models import Tile, Batch, BatchLead, BatchStats, TileStatus, BatchStatus, Lead, TargetArea, AreaStatus
from app.services.generator import GeneratorService
import logging

router = APIRouter(prefix="/generator", tags=["generator"])

def get_service(session: Session = Depends(get_session)) -> GeneratorService:
    return GeneratorService(session)

# --- Area Endpoints ---

@router.post("/areas", response_model=TargetArea)
def create_area(
    bbox: str,
    name: str | None = None,
    service: GeneratorService = Depends(get_service)
):
    """Create a new target area and seed its tiles"""
    try:
        # Parse bbox
        coords = [float(x.strip()) for x in bbox.split(",")]
        if len(coords) != 4:
            raise ValueError("Bbox must be 4 comma-separated numbers")
        min_lat, min_lon, max_lat, max_lon = coords
        
        # Create area
        area = TargetArea(
            name=name or f"Area {min_lat:.2f},{min_lon:.2f}",
            min_lat=min_lat,
            min_lon=min_lon,
            max_lat=max_lat,
            max_lon=max_lon
        )
        service.session.add(area)
        service.session.commit()
        service.session.refresh(area)
        
        # Seed tiles for this area
        service.seed_grid(min_lat, min_lon, max_lat, max_lon, area_id=area.id)
        
        # Count tiles
        tiles = service.session.exec(select(Tile).where(Tile.area_id == area.id)).all()
        area.total_tiles = len(tiles)
        service.session.add(area)
        service.session.commit()
        service.session.refresh(area)
        
        return area
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid area creation: {e}")

@router.get("/areas")
def list_areas(session: Session = Depends(get_session)):
    """Get all target areas"""
    areas = session.exec(select(TargetArea)).all()
    return areas

@router.post("/areas/{area_id}/process")
async def process_area(
    area_id: int,
    background_tasks: BackgroundTasks,
    service: GeneratorService = Depends(get_service)
):
    """Process all tiles in an area sequentially"""
    logger.info(f"API request: process_area({area_id})")
    area = service.session.get(TargetArea, area_id)
    if not area:
        logger.error(f"Area {area_id} not found")
        raise HTTPException(status_code=404, detail="Area not found")
    
    # Update area status
    area.status = AreaStatus.processing
    service.session.add(area)
    service.session.commit()
    logger.info(f"Updated area status to processing")
    
    # Get all tiles
    tiles = service.session.exec(select(Tile).where(Tile.area_id == area_id)).all()
    logger.info(f"Found {len(tiles)} tiles for area {area_id}")
    
    # Process each tile (create batch and run)
    queued_count = 0
    for tile in tiles:
        # Skip already scraped
        if tile.status == TileStatus.scraped:
            continue
            
        # Create and run batch
        batch = service.create_batch(tile.id)
        background_tasks.add_task(service.run_batch, batch.id)
        queued_count += 1
    
    logger.info(f"Queued {queued_count} tiles for background processing")
    return {"message": f"Processing {len(tiles)} tiles in area {area_id}", "area_id": area_id}

@router.delete("/areas/{area_id}")
def delete_area(area_id: int, session: Session = Depends(get_session)):
    """Delete an area and all its tiles/batches"""
    area = session.get(TargetArea, area_id)
    if not area:
        raise HTTPException(status_code=404, detail="Area not found")
    
    # Delete all tiles and their batches
    tiles = session.exec(select(Tile).where(Tile.area_id == area_id)).all()
    for tile in tiles:
        # Delete batches
        batches = session.exec(select(Batch).where(Batch.tile_id == tile.id)).all()
        for batch in batches:
            session.exec(delete(BatchLead).where(BatchLead.batch_id == batch.id))
            session.exec(delete(BatchStats).where(BatchStats.batch_id == batch.id))
            session.delete(batch)
        session.delete(tile)
    
    # Delete area
    try:
        session.delete(area)
        session.commit()
    except Exception as e:
        logger.error(f"Failed to delete area {area_id}: {e}")
        session.rollback()
        raise HTTPException(status_code=500, detail=f"Database error deleting area: {str(e)}")

    return {"message": f"Deleted area {area_id} and {len(tiles)} tiles"}

# --- Tile Endpoints ---
logger = logging.getLogger("api.generator")

def get_service(session: Session = Depends(get_session)) -> GeneratorService:
    return GeneratorService(session)

@router.get("/tiles", response_model=List[Tile])
def get_tiles(session: Session = Depends(get_session)):
    return session.exec(select(Tile)).all()

@router.post("/tiles/seed")
def seed_tiles(bbox: str, session: Session = Depends(get_session)):
    # bbox should be like "min_lat,min_lon,max_lat,max_lon"
    try:
        coords = list(map(float, bbox.split(",")))
        if len(coords) != 4:
            raise HTTPException(status_code=400, detail="bbox must be min_lat,min_lon,max_lat,max_lon")
        
        service = GeneratorService(session)
        service.seed_grid(*coords)  # Unpack coords as individual arguments
        return {"message": "Seeded"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid bbox or error: {e}")

@router.delete("/tiles")
def delete_all_tiles(session: Session = Depends(get_session)):
    """Delete all tiles and associated batches"""
    from sqlmodel import select, delete
    
    # Get all tiles
    tiles = session.exec(select(Tile)).all()
    tile_count = len(tiles)
    
    # Delete all batches and their associated data
    batches = session.exec(select(Batch)).all()
    batch_count = len(batches)
    
    for batch in batches:
        # Delete batch leads
        session.exec(delete(BatchLead).where(BatchLead.batch_id == batch.id))
        # Delete batch stats  
        session.exec(delete(BatchStats).where(BatchStats.batch_id == batch.id))
        # Delete batch
        session.delete(batch)
    
    # Delete all tiles
    for tile in tiles:
        session.delete(tile)
    
    session.commit()
    return {"message": f"Deleted {tile_count} tiles and {batch_count} batches"}

@router.delete("/batches")
def delete_all_batches(session: Session = Depends(get_session)):
    """Delete all batches (but keep tiles)"""
    from sqlmodel import select, delete
    
    batches = session.exec(select(Batch)).all()
    batch_count = len(batches)
    
    for batch in batches:
        # Delete batch leads
        session.exec(delete(BatchLead).where(BatchLead.batch_id == batch.id))
        # Delete batch stats
        session.exec(delete(BatchStats).where(BatchStats.batch_id == batch.id))
        # Delete batch
        session.delete(batch)
    
    session.commit()
    return {"message": f"Deleted {batch_count} batches"}

@router.delete("/tiles/{tile_id}")
def delete_tile(tile_id: int, session: Session = Depends(get_session)):
    """Delete a specific tile"""
    tile = session.get(Tile, tile_id)
    if not tile:
        raise HTTPException(status_code=404, detail="Tile not found")
    
    # Also delete any associated batches and batch leads for this tile
    from sqlmodel import select, delete
    batches = session.exec(select(Batch).where(Batch.tile_id == tile_id)).all()
    for batch in batches:
        # Delete batch leads
        session.exec(delete(BatchLead).where(BatchLead.batch_id == batch.id))
        # Delete batch stats
        session.exec(delete(BatchStats).where(BatchStats.batch_id == batch.id))
        # Delete batch
        session.delete(batch)
    
    # Delete the tile
    session.delete(tile)
    session.commit()
    return {"message": "Tile deleted"}

@router.post("/batches", response_model=Batch)
def create_batch(
    tile_id: int, 
    background_tasks: BackgroundTasks,
    service: GeneratorService = Depends(get_service)
):
    tile = service.session.get(Tile, tile_id)
    if not tile:
        raise HTTPException(status_code=404, detail="Tile not found")
    
    # Check active batch
    # partial index logic assumed, here simple check
    existing = service.session.exec(select(Batch).where(Batch.status.in_(["queued", "scraping", "ready"])).where(Batch.tile_id == tile_id)).first()
    if existing:
         raise HTTPException(status_code=400, detail=f"Active batch {existing.id} exists for this tile")

    batch = service.create_batch(tile_id)
    
    # Run in background (simple async). For prod, use Celery/arq.
    background_tasks.add_task(service.run_batch, batch.id)
    
    return batch

@router.get("/batches/{batch_id}", response_model=Batch)
def get_batch(batch_id: str, session: Session = Depends(get_session)):
    batch = session.get(Batch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    return batch

@router.get("/batches/{batch_id}/analytics")
def get_batch_analytics(batch_id: str, session: Session = Depends(get_session)):
    """Get data quality analytics for a batch"""
    batch = session.get(Batch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    
    leads = session.exec(select(BatchLead).where(BatchLead.batch_id == batch_id)).all()
    total = len(leads)
    
    if total == 0:
        return {"total": 0, "fields": {}}
    
    # Calculate completeness for each field
    analytics = {
        "total": total,
        "fields": {
            "name": {
                "filled": sum(1 for l in leads if l.name),
                "empty": sum(1 for l in leads if not l.name),
                "percentage": round(sum(1 for l in leads if l.name) / total * 100, 1)
            },
            "address": {
                "filled": sum(1 for l in leads if l.address),
                "empty": sum(1 for l in leads if not l.address),
                "percentage": round(sum(1 for l in leads if l.address) / total * 100, 1)
            },
            "phone": {
                "filled": sum(1 for l in leads if l.data and l.data.get("phone")),
                "empty": sum(1 for l in leads if not (l.data and l.data.get("phone"))),
                "percentage": round(sum(1 for l in leads if l.data and l.data.get("phone")) / total * 100, 1)
            },
            "website": {
                "filled": sum(1 for l in leads if l.data and l.data.get("website")),
                "empty": sum(1 for l in leads if not (l.data and l.data.get("website"))),
                "percentage": round(sum(1 for l in leads if l.data and l.data.get("website")) / total * 100, 1)
            },
            "industry": {
                "filled": sum(1 for l in leads if l.data and l.data.get("industry")),
                "empty": sum(1 for l in leads if not (l.data and l.data.get("industry"))),
                "percentage": round(sum(1 for l in leads if l.data and l.data.get("industry")) / total * 100, 1)
            },
            "roof_size_m2": {
                "filled": sum(1 for l in leads if l.roof_size_m2),
                "empty": sum(1 for l in leads if not l.roof_size_m2),
                "percentage": round(sum(1 for l in leads if l.roof_size_m2) / total * 100, 1)
            },
            "coordinates": {
                "filled": sum(1 for l in leads if l.lat and l.lon),
                "empty": sum(1 for l in leads if not (l.lat and l.lon)),
                "percentage": round(sum(1 for l in leads if l.lat and l.lon) / total * 100, 1)
            }
        }
    }
    
    return analytics

@router.get("/batches/{batch_id}/leads", response_model=List[BatchLead])
def get_batch_leads(batch_id: str, session: Session = Depends(get_session)):
    return session.exec(select(BatchLead).where(BatchLead.batch_id == batch_id)).all()

@router.get("/batches/{batch_id}/stats", response_model=Optional[BatchStats])
def get_batch_stats(batch_id: str, session: Session = Depends(get_session)):
    return session.get(BatchStats, batch_id)

@router.post("/batches/{batch_id}/import")
def import_batch(batch_id: str, session: Session = Depends(get_session)):
    batch = session.get(Batch, batch_id)
    if not batch or batch.status != BatchStatus.ready:
        raise HTTPException(status_code=400, detail="Batch not ready")
        
    leads = session.exec(select(BatchLead).where(BatchLead.batch_id == batch_id)).all()
    count = 0
    for bl in leads:
        # Create real lead
        # Deduplication check?
        existing = session.exec(select(Lead).where(Lead.name == bl.name).where(Lead.lat == bl.lat)).first()
        if existing: continue
        
        # Extract phone, website, industry from data field
        phone = bl.data.get("phone") if bl.data else None
        website = bl.data.get("website") if bl.data else None
        industry = bl.data.get("industry") if bl.data else None
        
        new_lead = Lead(
            name=bl.name or "Unknown",
            address=bl.address,
            lat=bl.lat,
            lon=bl.lon,
            phone=phone,
            website=website,
            industry=industry,
            roof_size_m2=bl.roof_size_m2,
            score=int(bl.score) if bl.score else 0,
            status="offen", 
        )
        session.add(new_lead)
        count += 1
        
    # Mark tile scraped
    tile = session.get(Tile, batch.tile_id)
    tile.status = TileStatus.scraped
    tile.scraped_at = datetime.utcnow()
    tile.last_batch_id = batch.id
    
    # Cleanup batch leads? Or keep them? User said "no discarded leads memory", but these are IMPORTED.
    # Plan said "Clear batch tables".
    session.exec(select(BatchLead).where(BatchLead.batch_id == batch_id)).all() # logic above already loaded them
    # Deleting all matching
    # session.exec(delete(BatchLead)...) -> SQLModel delete is via object usually
    for bl in leads:
        session.delete(bl)
        
    # Update batch
    batch.status = BatchStatus.imported
    session.add(batch)
    session.add(tile)
    session.commit()
    
    return {"imported": count}

@router.post("/batches/{batch_id}/discard")
def discard_batch(batch_id: str, session: Session = Depends(get_session)):
    batch = session.get(Batch, batch_id)
    if not batch: raise HTTPException(status_code=404)
    
    # Delete leads
    leads = session.exec(select(BatchLead).where(BatchLead.batch_id == batch_id)).all()
    for bl in leads:
        session.delete(bl)
        
    # Delete stats
    stats = session.get(BatchStats, batch_id)
    if stats: session.delete(stats)
    
    batch.status = BatchStatus.cleared
    session.add(batch)
    session.commit()
    return {"status": "discarded"}
