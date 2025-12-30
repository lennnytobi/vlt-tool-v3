import requests
import json
import logging
import time
import random
import math
from datetime import datetime
from typing import List, Dict, Optional, Tuple

from ..config import cfg
from ..config import cfg
from ..db import get_db, get_system_status
from ..utils import get_logger, utc_now_iso

logger = get_logger("osm")

class OSMOverpassClient:
    def __init__(self):
        self.endpoints = cfg.get("overpass.endpoints", ["https://overpass-api.de/api/interpreter"])
        self.endpoint_idx = 0
        self.timeout = cfg.get("overpass.timeout_hint_sec", 60)
        self.user_agent = cfg.get("overpass.user_agent", "LeadGenBot/1.0")
        self.max_retries = cfg.get("overpass.max_retries", 5)
        
        self.min_success_delay = cfg.get("overpass.min_success_delay_sec", 1.5)
        self.success_delay_factor = cfg.get("overpass.success_delay_factor", 0.3)
        
        self.query_config = cfg.get("osm_query", {})

    def _get_current_endpoint(self) -> str:
        return self.endpoints[self.endpoint_idx]

    def _rotate_endpoint(self):
        self.endpoint_idx = (self.endpoint_idx + 1) % len(self.endpoints)
        logger.info(f"Rotated to endpoint: {self._get_current_endpoint()}")

    def _build_query(self, bbox: Tuple[float, float, float, float]) -> str:
        min_lat, min_lon, max_lat, max_lon = bbox
        bbox_str = f"{min_lat},{min_lon},{max_lat},{max_lon}"
        
        # Build tag filters
        filters = []
        if self.query_config.get("require_name"):
            name_part = '["name"]'
        else:
            name_part = ''
        
        tags = self.query_config.get("tags", {})
        if tags.get("industrial"):
            filters.append(f'nwr{name_part}["industrial"]({bbox_str});')
        if tags.get("office"):
            filters.append(f'nwr{name_part}["office"]({bbox_str});')
        
        shop_regex = tags.get("shop_regex")
        if shop_regex:
            filters.append(f'nwr{name_part}["shop"~"{shop_regex}"]({bbox_str});')
            
        union_block = "\n  ".join(filters)
        
        # out center tags; is better for ways/relations
        q = f"""
        [out:json][timeout:{self.timeout}];
        (
          {union_block}
        );
        out center tags;
        """
        return q

    def run_query(self, bbox: Tuple[float, float, float, float]) -> Dict:
        q = self._build_query(bbox)
        
        attempt = 0
        while attempt <= self.max_retries:
            endpoint = self._get_current_endpoint()
            headers = {"User-Agent": self.user_agent}
            
            start_time = time.time()
            try:
                # We use data=... for POST
                resp = requests.post(endpoint, data={"data": q}, headers=headers, timeout=self.timeout + 10)
                duration = time.time() - start_time
                
                # Check 429
                if resp.status_code == 429:
                    # Backoff
                    sleep_time = min(120, 2 * (2 ** attempt)) + random.uniform(0.1, 0.5)
                    logger.warning(f"429 Rate limit at {endpoint}. Sleeping {sleep_time:.2f}s...")
                    time.sleep(sleep_time)
                    attempt += 1
                    continue
                
                if resp.status_code >= 500:
                    logger.warning(f"5xx error at {endpoint}. Retrying...")
                    self._rotate_endpoint()
                    attempt += 1
                    time.sleep(2)
                    continue
                
                # Check content for text errors even if 200 OK (some APIs do this) or 400
                if resp.status_code != 200:
                    resp.raise_for_status()
                
                # Success
                # Pacing
                delay = max(self.min_success_delay, self.success_delay_factor * duration) + random.uniform(0.1, 0.5)
                time.sleep(delay)
                
                return resp.json()

            except (requests.RequestException, Exception) as e:
                # Check for timeouts in text if available
                # But here we catch network errors
                logger.error(f"Request failed: {e}")
                attempt += 1
                time.sleep(2)
        
        raise RuntimeError(f"Max retries exceeded for bbox {bbox}")


class TileManager:
    def __init__(self):
        self.mode = cfg.get("overpass.tile_mode", "medium")
        sizes = cfg.get("overpass.tile_sizes", {})
        self.lat_size = sizes.get(self.mode, {}).get("lat", 0.18)
        self.lon_size = sizes.get(self.mode, {}).get("lon", 0.29)
        
        self.max_depth = cfg.get("overpass.max_depth", 6)
        self.min_lat_size = cfg.get("overpass.min_tile_lat_deg", 0.0225)
        self.min_lon_size = cfg.get("overpass.min_tile_lon_deg", 0.036)

    def seed_bbox(self, min_lat, min_lon, max_lat, max_lon):
        # Grid generation
        lat = min_lat
        count = 0
        with get_db() as conn:
            while lat < max_lat:
                lon = min_lon
                next_lat = min(lat + self.lat_size, max_lat)
                while lon < max_lon:
                    next_lon = min(lon + self.lon_size, max_lon)
                    
                    conn.execute(
                        """
                        INSERT INTO osm_tiles (min_lat, min_lon, max_lat, max_lon, depth, status, updated_at)
                        VALUES (?, ?, ?, ?, 0, 'pending', ?)
                        """,
                        (lat, lon, next_lat, next_lon, utc_now_iso())
                    )
                    count += 1
                    lon = next_lon
                lat = next_lat
        logger.info(f"Seeded {count} tiles for bbox {min_lat},{min_lon},{max_lat},{max_lon}")

    def seed_country_de(self):
        # Approx Germany BBox: 47.2, 5.8, 55.1, 15.1
        self.seed_bbox(47.2, 5.8, 55.1, 15.1)

    def split_tile(self, tile_id: int, reason: str):
        with get_db() as conn:
            row = conn.execute("SELECT * FROM osm_tiles WHERE tile_id=?", (tile_id,)).fetchone()
            if not row: return

            min_lat, min_lon = row["min_lat"], row["min_lon"]
            max_lat, max_lon = row["max_lat"], row["max_lon"]
            depth = row["depth"]
            
            # Check limits
            curr_lat_size = max_lat - min_lat
            curr_lon_size = max_lon - min_lon
            
            if depth >= self.max_depth or curr_lat_size < self.min_lat_size or curr_lon_size < self.min_lon_size:
                logger.error(f"Tile {tile_id} failed splitting criteria ({reason}). Marking failed_smallest.")
                conn.execute("UPDATE osm_tiles SET status='failed_smallest', last_error=?, updated_at=? WHERE tile_id=?", 
                             (reason, utc_now_iso(), tile_id))
                return

            # Quadtree split
            mid_lat = (min_lat + max_lat) / 2
            mid_lon = (min_lon + max_lon) / 2
            
            subtiles = [
                (min_lat, min_lon, mid_lat, mid_lon),
                (min_lat, mid_lon, mid_lat, max_lon),
                (mid_lat, min_lon, max_lat, mid_lon),
                (mid_lat, mid_lon, max_lat, max_lon),
            ]
            
            for b in subtiles:
                conn.execute(
                    """
                    INSERT INTO osm_tiles (min_lat, min_lon, max_lat, max_lon, depth, status, updated_at)
                    VALUES (?, ?, ?, ?, ?, 'pending', ?)
                    """,
                    (b[0], b[1], b[2], b[3], depth + 1, utc_now_iso())
                )
            
            # Update parent
            conn.execute("UPDATE osm_tiles SET status='split', last_error=?, updated_at=? WHERE tile_id=?", 
                         (reason, utc_now_iso(), tile_id))
            logger.info(f"Split tile {tile_id} (depth {depth}->{depth+1}) due to {reason}")

    def process_next(self) -> bool:
        client = OSMOverpassClient()
        
        with get_db() as conn:
            # Prefer deeper tiles? Or BFS? BFS is fine.
            tile = conn.execute(
                "SELECT * FROM osm_tiles WHERE status='pending' ORDER BY depth ASC, tile_id ASC LIMIT 1"
            ).fetchone()
        
        if not tile:
            return False

        tile_id = tile["tile_id"]
        bbox = (tile["min_lat"], tile["min_lon"], tile["max_lat"], tile["max_lon"])
        
        logger.info(f"Processing tile {tile_id} d={tile['depth']}...")
        
        try:
            data = client.run_query(bbox)
            self._ingest(data)
            with get_db() as conn:
                conn.execute("UPDATE osm_tiles SET status='done', updated_at=? WHERE tile_id=?", (utc_now_iso(), tile_id))
        except RuntimeError as e:
            # Network/MaxRetry failure
            # If it's a timeout/memory issue, strict refactor implies we split.
            # But client.run_query hides some details. Let's assume generic failure -> split if it looks like capacity.
            # But wait, run_query raises RuntimeError on max retries.
            # We need to distinguish hard errors vs capacity.
            # For simplicity, if it failed after retires, we split.
            logger.warning(f"Tile {tile_id} failed: {e}. Splitting...")
            self.split_tile(tile_id, str(e))
        except Exception as e:
            logger.error(f"Tile {tile_id} unexpected error: {e}")
            self.split_tile(tile_id, str(e)) # Safe fallback
            
        return True

    def _ingest(self, data: Dict):
        elements = data.get("elements", [])
        if not elements: return
        
        count = 0
        with get_db() as conn:
            for el in elements:
                _type = el.get("type")
                _id = el.get("id")
                tags = el.get("tags", {})
                
                name = tags.get("name")
                if not name: continue
                
                # Center priority
                lat, lon = None, None
                center = el.get("center")
                if center:
                    lat, lon = center.get("lat"), center.get("lon")
                elif "lat" in el and "lon" in el:
                    lat, lon = el.get("lat"), el.get("lon")
                
                if lat is None or lon is None: continue

                # Address
                street = tags.get("addr:street", "")
                housenumber = tags.get("addr:housenumber", "")
                postcode = tags.get("addr:postcode", "")
                city = tags.get("addr:city", "")
                addr_parts = [p for p in [street, housenumber, postcode, city] if p]
                address_raw = ", ".join(addr_parts) if addr_parts else None

                source_id = f"osm:{_type}/{_id}"
                
                # Extras
                phone = tags.get("phone") or tags.get("contact:phone")
                website = tags.get("website") or tags.get("contact:website")
                
                # Infer industry
                ind = tags.get("industrial") or tags.get("office") or tags.get("shop")
                
                try:
                    conn.execute(
                        """
                        INSERT INTO lead_pool 
                        (source, source_id, name, address_raw, lat, lon, phone, website, industry, status, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)
                        ON CONFLICT(source, source_id) DO UPDATE SET
                            name=excluded.name,
                            address_raw=excluded.address_raw,
                            lat=excluded.lat,
                            lon=excluded.lon,
                            updated_at=excluded.updated_at
                        """,
                        ("osm", source_id, name, address_raw, lat, lon, phone, website, ind, utc_now_iso(), utc_now_iso())
                    )
                    count += 1
                except:
                    pass
        logger.info(f"Ingested {count} leads.")

def run_osm_pipeline(bbox: str = None, country: str = None):
    tm = TileManager()
    
    with get_db() as conn:
        c = conn.execute("SELECT COUNT(*) as c FROM osm_tiles").fetchone()["c"]
        if c == 0:
            if bbox:
                min_lat, min_lon, max_lat, max_lon = map(float, bbox.split(","))
                tm.seed_bbox(min_lat, min_lon, max_lat, max_lon)
            elif country == "DE":
                tm.seed_country_de()
            else:
                logger.info("No tiles and no seed command. Nothing to do.")
                return

    logger.info("Starting OSM worker...")
    while True:
        status = get_system_status()
        if status == "stopped":
            logger.info("System stopped. Exiting.")
            break
        if status == "paused":
            logger.info("System paused. Sleeping 5s...")
            time.sleep(5)
            continue

        processed = tm.process_next()
        if not processed:
            logger.info("No more pending tiles.")
            break
