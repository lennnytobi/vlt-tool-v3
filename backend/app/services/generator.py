
import requests
import json
import logging
import time
import random
import math
from datetime import datetime
from typing import List, Dict, Optional, Tuple, Any
from sqlmodel import Session, select
from app.models import Tile, TileStatus, Batch, BatchStatus, BatchLead, BatchStats, TargetArea, AreaStatus
from shapely.geometry import shape, Polygon, MultiPolygon, box
from pyproj import Geod
from functools import partial
import shapely.ops as ops
import uuid

# Configure logging
logger = logging.getLogger("generator")
logging.basicConfig(level=logging.INFO)

# --- Configuration Constants ---
# --- Configuration Constants ---
OVERPASS_URLS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter", 
    "https://lz4.overpass-api.de/api/interpreter"
]
USER_AGENT = "VLT-LeadGen/1.0"
# Reduced to ~2km to prevent timeouts when fetching building geometries
TILE_LAT_SIZE = 0.02 
TILE_LON_SIZE = 0.02

class GeoProcessor:
    """Handles geographic calculations including geodesic area computation"""
    def __init__(self):
        # WGS84 ellipsoid for accurate geodesic calculations
        self.geod = Geod(ellps='WGS84')
    
    def compute_area_m2(self, geom) -> float:
        """
        Compute geodesic area of a polygon in square meters.
        Uses pyproj for accurate calculation on WGS84 ellipsoid.
        """
        from shapely.geometry import Polygon, MultiPolygon
        
        if isinstance(geom, MultiPolygon):
            # Sum areas of all polygons
            return sum(self.compute_area_m2(p) for p in geom.geoms)
        
        if not isinstance(geom, Polygon):
            return 0.0
        
        # Get exterior ring coordinates
        coords = list(geom.exterior.coords)
        if len(coords) < 4:
            return 0.0
        
        # Extract lon, lat arrays
        lons = [c[0] for c in coords]
        lats = [c[1] for c in coords]
        
        # Calculate geodesic area
        area, _ = self.geod.polygon_area_perimeter(lons, lats)
        
        # Return absolute value (area can be negative depending on winding order)
        return abs(area)

class OSMClient:
    def __init__(self):
        self.endpoints = OVERPASS_URLS
        self.endpoint_idx = 0
        self.timeout = 60
        self.max_retries = 5
        self.endpoint = self.endpoints[0]

    def _rotate_endpoint(self):
        self.endpoint_idx = (self.endpoint_idx + 1) % len(self.endpoints)
        self.endpoint = self.endpoints[self.endpoint_idx]
        logger.info(f"Rotated Overpass endpoint to: {self.endpoint}")

    def _run_query_robust(self, query: str) -> Dict:
        """Run query with retries, backoff, and endpoint rotation"""
        attempt = 0
        while attempt <= self.max_retries:
            try:
                headers = {"User-Agent": USER_AGENT}
                logger.info(f"Querying Overpass ({self.endpoint})... Attempt {attempt+1}")
                start_time = time.time()
                
                resp = requests.post(self.endpoint, data={"data": query}, headers=headers, timeout=self.timeout + 10)
                
                # Check 429 Rate Limit
                if resp.status_code == 429:
                    sleep_time = min(60, 2 * (2 ** attempt)) + random.uniform(0.1, 0.5)
                    logger.warning(f"Overpass 429 Rate Limit. Sleeping {sleep_time:.1f}s...")
                    time.sleep(sleep_time)
                    attempt += 1
                    continue
                
                # Check 5xx Server Error -> Rotate
                if resp.status_code >= 500:
                    logger.warning(f"Overpass {resp.status_code} Error. Rotating endpoint...")
                    self._rotate_endpoint()
                    time.sleep(2)
                    attempt += 1
                    continue
                    
                resp.raise_for_status()
                data = resp.json()
                
                duration = time.time() - start_time
                logger.info(f"Query success in {duration:.2f}s")
                return data
                
            except requests.RequestException as e:
                logger.error(f"Request failed: {e}")
                self._rotate_endpoint()
                time.sleep(2)
                attempt += 1
                
        # If we get here, all retries failed
        logger.error("Max retries exceeded for Overpass query.")
        return {}

    def fetch_buildings(self, bbox: Tuple[float, float, float, float]) -> List[Dict]:
        """
        Fetch business entities from Overpass for the given bbox.
        """
        min_lat, min_lon, max_lat, max_lon = bbox
        
        query = f"""
        [out:json][timeout:{self.timeout}];
        (
          nwr["name"]["industrial"]({min_lat},{min_lon},{max_lat},{max_lon});
          nwr["name"]["office"]({min_lat},{min_lon},{max_lat},{max_lon});
          nwr["name"]["shop"]({min_lat},{min_lon},{max_lat},{max_lon});
          nwr["name"]["craft"]({min_lat},{min_lon},{max_lat},{max_lon});
          nwr["name"]["building"~"commercial|retail|industrial"]({min_lat},{min_lon},{max_lat},{max_lon});
        );
        out center tags;
        """
        
        data = self._run_query_robust(query)
        return self._parse_overpass_response(data)

    def fetch_building_geometries(self, bbox: Tuple[float, float, float, float]) -> List[Dict]:
        """
        Fetch buildings WITH geometry for accurate roof area calculation.
        """
        min_lat, min_lon, max_lat, max_lon = bbox
        
        # Query buildings with full geometry
        query = f"""
        [out:json][timeout:{self.timeout}];
        (
          way["building"]({min_lat},{min_lon},{max_lat},{max_lon});
          relation["building"]({min_lat},{min_lon},{max_lat},{max_lon});
        );
        out geom;
        """
        
        data = self._run_query_robust(query)
        return self._parse_building_geometries(data)

    def _parse_building_geometries(self, data: Dict) -> List[Dict]:
        """
        Parse Overpass 'out geom' format into building polygons.
        """
        from shapely.geometry import Polygon, MultiPolygon
        
        elements = data.get("elements", [])
        results = []
        
        for el in elements:
            try:
                tags = el.get("tags", {})
                osm_type = el.get("type")
                osm_id = el.get("id")
                
                geom = None
                
                # Handle Way (simple building)
                if osm_type == "way" and "geometry" in el:
                    coords = [[pt["lon"], pt["lat"]] for pt in el["geometry"]]
                    # Ensure closed ring
                    if coords[0] != coords[-1]:
                        coords.append(coords[0])
                    if len(coords) >= 4:
                        try:
                            geom = Polygon(coords)
                            # Fix invalid geometries
                            if not geom.is_valid:
                                geom = geom.buffer(0)
                        except:
                            continue
                
                # Relations omitted for simplicity/performance in this robust version unless needed 
                # (Hybrid approach focuses on Ways mostly for speed, Relations are heavy)
                
                if geom and not geom.is_empty and geom.is_valid:
                    # Get centroid for later spatial matching
                    centroid = geom.centroid
                    
                    results.append({
                        "source": "osm",
                        "source_id": f"{osm_type}/{osm_id}",
                        "geometry": geom,
                        "centroid_lat": centroid.y,
                        "centroid_lon": centroid.x,
                        "tags": tags
                    })
            except Exception as e:
                pass  # Skip broken items
                
        return results

    def _parse_overpass_response(self, data: Dict) -> List[Dict]:
        """
        Parse Overpass JSON 'out center tags' format into a list of dicts.
        """
        elements = data.get("elements", [])
        results = []
        
        for el in elements:
            try:
                tags = el.get("tags", {})
                osm_type = el.get("type")
                osm_id = el.get("id")
                
                # Extract coordinates - priority: center field, then direct lat/lon
                lat, lon = None, None
                center = el.get("center")
                if center:
                    lat, lon = center.get("lat"), center.get("lon")
                elif "lat" in el and "lon" in el:
                    lat, lon = el.get("lat"), el.get("lon")
                
                if lat is None or lon is None:
                    continue
                
                results.append({
                    "source": "osm",
                    "source_id": f"{osm_type}/{osm_id}",
                    "lat": lat,
                    "lon": lon,
                    "tags": tags
                })
            except Exception as e:
                pass 
                
        return results

class GeneratorService:
    def __init__(self, session: Session): 
        self.session = session
        self.osm = OSMClient()
        self.geo = GeoProcessor()
        
        # Ensure console logging
        if not any(isinstance(h, logging.StreamHandler) for h in logger.handlers):
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

    def get_tiles(self) -> List[Tile]: 
        return self.session.exec(select(Tile)).all()

    def seed_grid(self, min_lat, min_lon, max_lat, max_lon, area_id: int | None = None):
        """
        Creates grid tiles for the given bounding box.
        """
        logger.info(f"seed_grid called: bbox=({min_lat}, {min_lon}, {max_lat}, {max_lon}), area_id={area_id}")
        
        # Use smaller tiles for robustness
        lat_step = TILE_LAT_SIZE
        lon_step = TILE_LON_SIZE
        
        tile_count = 0
        lat = min_lat
        while lat < max_lat:
            lon = min_lon
            next_lat = min(lat + lat_step, max_lat)
            while lon < max_lon:
                next_lon = min(lon + lon_step, max_lon)
                
                tile = Tile(
                    area_id=area_id,
                    min_lat=lat, min_lon=lon,
                    max_lat=next_lat, max_lon=next_lon,
                    status=TileStatus.new
                )
                self.session.add(tile)
                tile_count += 1
                lon = next_lon
            lat = next_lat
        
        self.session.commit()
        logger.info(f"seed_grid completed: created {tile_count} tiles (size ~2km), committed to DB")

    def create_batch(self, tile_id: int, params: Dict[str, Any] = {}, custom_id: int = None) -> Batch:
        # If custom_id is provided, use it. Otherwise, let DB auto-increment (if None) or generate one?
        # Since we switched to INT, we cannot use uuid.uuid4().
        # If no custom_id is passed, we pass None to let SQLModel/DB handle auto-increment if configured?
        # But Batch.id is Optional[int]. SQLModel usually treats None as AutoIncrement for Primary Key.
        
        batch = Batch(tile_id=tile_id, params=params, id=custom_id)
        self.session.add(batch)
        self.session.commit()
        return batch

    def run_batch(self, batch_id: int):
        """
        Execute the scraping process for a batch.
        Intended to run as a background task.
        """
        batch = self.session.get(Batch, batch_id)
        if not batch: return
        
        try:
            batch.status = BatchStatus.scraping
            self.session.add(batch)
            self.session.commit()
            
            tile = self.session.get(Tile, batch.tile_id)
            bbox = (tile.min_lat, tile.min_lon, tile.max_lat, tile.max_lon)
            
            # HYBRID APPROACH: Fetch both buildings AND businesses
            logger.info(f"Fetching buildings with geometry for roof calculation...")
            buildings = self.osm.fetch_building_geometries(bbox)
            logger.info(f"Found {len(buildings)} buildings with geometry")
            
            logger.info(f"Fetching business entities for contact info...")
            businesses = self.osm.fetch_buildings(bbox)  # This gets business POIs
            logger.info(f"Found {len(businesses)} business entities")
            
            # Calculate roof areas for all buildings
            logger.info(f"Calculating roof areas for {len(buildings)} buildings...")
            building_with_areas = []
            for b in buildings:
                try:
                    area = self.geo.compute_area_m2(b["geometry"])
                    # Filter out tiny and huge buildings
                    if 50 <= area <= 100000:  # Between 50m² and 10 hectares
                        b["roof_area_m2"] = round(area, 2)
                        b["roof_confidence"] = "high"
                        building_with_areas.append(b)
                except Exception as e:
                    logger.warning(f"Failed to calculate area for building: {e}")
            
            logger.info(f"{len(building_with_areas)} buildings after area filtering")
            
            # Spatial join: match businesses to nearest building within 50m
            from math import radians, cos, sin, asin, sqrt
            
            def haversine_distance(lat1, lon1, lat2, lon2):
                """Calculate distance in meters between two points"""
                R = 6371000  # Earth radius in meters
                dlat = radians(lat2 - lat1)
                dlon = radians(lon2 - lon1)
                a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
                c = 2 * asin(sqrt(a))
                return R * c
            
            # Create spatial index
            logger.info(f"Creating spatial index for {len(building_with_areas)} buildings...")
            building_index = {}
            for b in building_with_areas:
                key = (round(b["centroid_lat"], 3), round(b["centroid_lon"], 3))
                if key not in building_index:
                    building_index[key] = []
                building_index[key].append(b)
            
            logger.info(f"Spatial index created with {len(building_index)} grid cells.")
            
            candidates = []
            matched_count = 0
            matched_building_ids = set()
            
            # Match businesses to buildings
            logger.info(f"Attempting to match {len(businesses)} business entities to buildings...")
            for bus in businesses:
                tags = bus["tags"]
                
                # REQUIRED: Name
                name = tags.get("name")
                if not name:
                    continue
                
                # Skip religious
                if "religion" in tags:
                    continue
                
                # Extract contact info
                phone = tags.get("phone") or tags.get("contact:phone") or None
                website = tags.get("website") or tags.get("contact:website") or None
                industry = (tags.get("industrial") or tags.get("office") or 
                           tags.get("shop") or tags.get("craft") or tags.get("amenity") or None)
                
                # Address
                street = tags.get("addr:street", "")
                housenumber = tags.get("addr:housenumber", "")
                postcode = tags.get("addr:postcode", "")
                city = tags.get("addr:city", "")
                addr_parts = [p for p in [street, housenumber, postcode, city] if p]
                address = ", ".join(addr_parts) if addr_parts else None
                
                # Find nearest building within 50m
                bus_lat, bus_lon = bus["lat"], bus["lon"]
                nearest_building = None
                min_distance = 50.0  # Max 50m distance
                
                # Search in nearby cells
                for dlat in [-0.001, 0, 0.001]:
                    for dlon in [-0.001, 0, 0.001]:
                        key = (round(bus_lat + dlat, 3), round(bus_lon + dlon, 3))
                        for b in building_index.get(key, []):
                            dist = haversine_distance(bus_lat, bus_lon, b["centroid_lat"], b["centroid_lon"])
                            if dist < min_distance:
                                min_distance = dist
                                nearest_building = b
                
                # Use building's roof area if found, otherwise None
                roof_size = None
                roof_confidence = "none"
                if nearest_building:
                    roof_size = nearest_building["roof_area_m2"]
                    roof_confidence = "high"
                
                # FILTER: Skip if roof is smaller than 1000 sqm
                # (If NO roof is found, we currently keep it as lead with unknown size. 
                # But user said "every roof which is smaller than 1000... is not considered".
                # If roof_size is found and < 1000, skip.
                if roof_size is not None and roof_size < 1000:
                    continue
                    matched_count += 1
                    matched_building_ids.add(nearest_building["source_id"])
                
                # Calculate score
                # Calculate score (0-4)
                score = 0
                if roof_size:
                    if 2000 <= roof_size < 15000:
                        score += 3
                    elif 15000 <= roof_size < 35000:
                        score += 2
                    elif roof_size >= 35000:
                        score += 1
                
                if phone:
                    score += 1
                
                score = min(score, 4)
                
                # Store full data
                full_data = tags.copy()
                full_data["phone"] = phone
                full_data["website"] = website
                full_data["industry"] = industry
                full_data["roof_confidence"] = roof_confidence
                
                lead = BatchLead(
                    batch_id=batch.id,
                    source=bus["source"],
                    source_id=bus["source_id"],
                    name=name,
                    address=address,
                    lat=bus_lat,
                    lon=bus_lon,
                    roof_size_m2=roof_size,
                    score=score,
                    # Map new fields
                    phone=phone,
                    website=website,
                    industry=industry,
                    data=full_data
                )
                candidates.append(lead)
            
            logger.info(f"Created {len(candidates)} total candidates, {matched_count} matched with buildings.")

            
            # Save leads
            self.session.add_all(candidates)
            self.session.commit()
            logger.info(f"Saved {len(candidates)} candidates to database.")
            
            # Stats
            roof_sizes = [int(c.roof_size_m2) for c in candidates if c.roof_size_m2]
            buckets = {"0-100": 0, "100-500": 0, "500-1000": 0, "1000+": 0, "unknown": 0}
            for s in roof_sizes:
                if s < 100: buckets["0-100"] += 1
                elif s < 500: buckets["100-500"] += 1
                elif s < 1000: buckets["500-1000"] += 1
                else: buckets["1000+"] += 1
            buckets["unknown"] = len(candidates) - len(roof_sizes)
                
            stats = BatchStats(
                batch_id=batch.id,
                total_candidates=len(candidates),
                kept_candidates=len(candidates),
                roof_distribution=buckets
            )
            self.session.add(stats)
            
            batch.status = BatchStatus.ready
            self.session.commit()
            logger.info(f"Batch {batch.id} ready with {len(candidates)} leads")
            
        except Exception as e:
            logger.error(f"Batch failed: {e}")
            import traceback
            traceback.print_exc()
            batch.status = BatchStatus.failed
            self.session.commit()
            
        finally:
             # CHECK AREA COMPLETION
            try:
                self.session.refresh(batch)
                logger.info(f"Finally Check: Batch Status = {batch.status} (Expected: {BatchStatus.ready})")
                
                if tile and tile.area_id:
                     if batch.status == BatchStatus.ready:
                         # Explicit update to avoid session/object issues
                         from sqlmodel import update
                         stmt = update(Tile).where(Tile.id == tile.id).values(status=TileStatus.scraped)
                         self.session.exec(stmt)
                         self.session.commit()
                         
                         self.session.refresh(tile)
                         logger.info(f"Updated Tile {tile.id} to scraped (via explicit update). Current Status: {tile.status}")
                     else:
                         logger.warning(f"Batch not ready ({batch.status}), skipping tile {tile.id} update.")
                     
                     # Check for pending tiles
                     all_tiles = self.session.exec(select(Tile).where(Tile.area_id == tile.area_id)).all()
                     pending_tiles = [t for t in all_tiles if t.status != TileStatus.scraped]
                     
                     logger.info(f"Completion Check: Area {tile.area_id} has {len(all_tiles)} total, {len(pending_tiles)} pending.")
                     
                     if len(pending_tiles) == 0:
                         # All done!
                         area = self.session.get(TargetArea, tile.area_id)
                         if area:
                             area.status = AreaStatus.completed
                             self.session.add(area)
                             self.session.commit()
                             logger.info(f"AREA {area.id} COMPLETED!")
            except Exception as e:
                logger.error(f"Failed to check area completion: {e}")
