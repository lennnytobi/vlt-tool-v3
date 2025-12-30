import time
import requests
import json
import logging
import random
from typing import Optional, Dict
from datetime import datetime

from ..config import cfg
from ..config import cfg
from ..db import get_db, get_system_status
from ..utils import get_logger, utc_now_iso

logger = get_logger("geocode")

class StrictRateLimiter:
    def __init__(self):
        self.rps = cfg.get("nominatim.requests_per_second", 1.0)
        self.min_delay = cfg.get("nominatim.min_delay_sec", 1.1)
        self.last_call_time = 0.0

    def wait_for_slot(self):
        now = time.time()
        elapsed = now - self.last_call_time
        
        # Enforce min delay
        if elapsed < self.min_delay:
            to_sleep = self.min_delay - elapsed
            time.sleep(to_sleep)
        
        self.last_call_time = time.time()

class GeocodingWorker:
    def __init__(self):
        self.base_url = cfg.get("nominatim.base_url", "https://nominatim.openstreetmap.org/search")
        self.user_agent = cfg.get("nominatim.user_agent", "LeadGenBot/1.0")
        self.max_attempts = cfg.get("nominatim.max_attempts", 8)
        self.limiter = StrictRateLimiter()

    def geocode(self, address: str) -> Optional[Dict]:
        params = {
            "q": address,
            "format": "jsonv2",
            "limit": 1
        }
        headers = {"User-Agent": self.user_agent}
        
        attempt = 0
        while attempt < self.max_attempts:
            self.limiter.wait_for_slot()
            
            try:
                resp = requests.get(self.base_url, params=params, headers=headers, timeout=15)
                
                if resp.status_code == 429 or resp.status_code >= 500:
                    # Exponential backoff
                    sleep_s = min(120, 2 * (2 ** attempt)) + random.uniform(0.1, 0.5)
                    logger.warning(f"Nominatim {resp.status_code}. Sleeping {sleep_s:.2f}s")
                    time.sleep(sleep_s)
                    attempt += 1
                    continue
                
                resp.raise_for_status()
                data = resp.json()
                return data[0] if data else None
                
            except Exception as e:
                logger.error(f"Geocode error: {e}")
                attempt += 1
                time.sleep(1)
        
        return None  # Failed after retries

    def process_next(self) -> bool:
        with get_db() as conn:
            job = conn.execute(
                "SELECT * FROM geocode_jobs WHERE status='pending' ORDER BY job_id ASC LIMIT 1"
            ).fetchone()
        
        if not job:
            return False
            
        job_id = job["job_id"]
        address = job["address_raw"]
        
        logger.info(f"Geocoding {job_id}: {address[:40]}...")
        
        result = self.geocode(address)
        
        with get_db() as conn:
            if result:
                lat, lon = float(result["lat"]), float(result["lon"])
                meta = json.dumps(result)
                conn.execute(
                    "UPDATE geocode_jobs SET status='done', result_lat=?, result_lon=?, result_meta=?, updated_at=? WHERE job_id=?",
                    (lat, lon, meta, utc_now_iso(), job_id)
                )
                # Update lead_pool
                conn.execute(
                    "UPDATE lead_pool SET lat=?, lon=?, updated_at=? WHERE address_raw=?",
                    (lat, lon, utc_now_iso(), address)
                )
            else:
                conn.execute(
                    "UPDATE geocode_jobs SET status='failed', attempts=attempts+1, updated_at=? WHERE job_id=?",
                    (utc_now_iso(), job_id)
                )
        return True

def run_geocoder(once: bool = False):
    worker = GeocodingWorker()
    logger.info("Starting geocoding worker...")
    while True:
        status = get_system_status()
        if status == "stopped":
            logger.info("System stopped. Exiting.")
            break
        if status == "paused":
            logger.info("System paused. Sleeping 5s...")
            time.sleep(5)
            continue
            
        processed = worker.process_next()
        if not processed:
            if once: break
            time.sleep(5)
        # If processed, the rate limiter inside `geocode` handles the delay, 
        # but we might want a small loop delay if we want to be super safe. 
        # But StrictRateLimiter handles it.
