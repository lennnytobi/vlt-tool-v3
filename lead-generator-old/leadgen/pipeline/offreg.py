import requests
import time
import json
import logging
import hashlib
from typing import Optional, Dict, List, Any
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..config import cfg
from ..config import cfg
from ..db import get_db, get_system_status
from ..utils import get_logger, utc_now_iso

logger = get_logger("offreg")

class OffeneRegisterClient:
    def __init__(self):
        self.base_url = cfg.get("offreg.base_url", "https://db.offeneregister.de/openregister.json")
        self.batch_size = cfg.get("offreg.batch_size", 1000)
        self.user_agent = cfg.get("offreg.user_agent", "LeadGenBot/1.0")

    def get_cursor(self) -> int:
        with get_db() as conn:
            row = conn.execute(
                "SELECT last_rowid FROM offreg_cursor WHERE cursor_name='main'"
            ).fetchone()
            return row["last_rowid"] if row else 0

    def set_cursor(self, last_rowid: int):
        with get_db() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO offreg_cursor (cursor_name, last_rowid, updated_at)
                VALUES ('main', ?, ?)
                """,
                (last_rowid, utc_now_iso())
            )

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type(requests.RequestException)
    )
    def fetch_batch(self, last_rowid: int) -> Dict[str, Any]:
        """
        Fetch a batch of companies joining Names and Addresses.
        """
        # Complex join for efficiency
        # We target companies that have both a current name and a current address.
        sql = f"""
        SELECT 
            n.rowid as n_rowid,
            n.companyId, 
            n.name, 
            a.fullAddress
        FROM Names n 
        JOIN Addresses a ON a.companyId = n.companyId
        WHERE n.isCurrent=1 
          AND a.isCurrent=1 
          AND n.rowid > {last_rowid}
        ORDER BY n.rowid ASC
        LIMIT {self.batch_size}
        """
        
        params = {
            "sql": sql,
            "_shape": "objects" # Clean JSON list of objects
        }
        
        headers = {"User-Agent": self.user_agent}
        
        logger.info(f"Fetching batch > {last_rowid}...")
        resp = requests.get(self.base_url, params=params, headers=headers, timeout=30)
        if not resp.ok:
            logger.error(f"OffReg Error {resp.status_code}: {resp.text}")
        resp.raise_for_status()
        return resp.json()

    def run_batch(self) -> int:
        """
        Runs a single batch ingestion. Returns number of rows processed.
        """
        last_rowid = self.get_cursor()
        data = self.fetch_batch(last_rowid)
        
        rows = data.get("rows", [])
        if not rows:
            logger.info("No more rows to process.")
            return 0
        
        processed_count = 0
        max_rowid = last_rowid
        
        with get_db() as conn:
            for item in rows:
                n_rowid = item.get("n_rowid")
                company_id = item.get("companyId")
                name = item.get("name")
                address = item.get("fullAddress")
                
                if not (name and company_id):
                    continue
                
                # Update max seen rowid
                if n_rowid > max_rowid:
                    max_rowid = n_rowid
                
                # 1. Insert/Update Lead Pool
                # We use REPLACE or IGNORE strategies. 
                # Here we want to update if exists (upsert logic), or ignore if no changes.
                # SQLite upsert:
                try:
                    conn.execute(
                        """
                        INSERT INTO lead_pool 
                        (source, source_id, name, address_raw, status, created_at, updated_at)
                        VALUES (?, ?, ?, ?, 'new', ?, ?)
                        ON CONFLICT(source, source_id) DO UPDATE SET
                            name=excluded.name,
                            address_raw=excluded.address_raw,
                            updated_at=excluded.updated_at
                        """,
                        (
                            "offreg", 
                            str(company_id), 
                            name, 
                            address, 
                            utc_now_iso(), 
                            utc_now_iso()
                        )
                    )
                except Exception as e:
                    logger.error(f"Error inserting {company_id}: {e}")
                    continue

                # 2. Schedule Geocoding if we have an address
                if address:
                    # Create address hash to prevent dupe jobs
                    addr_hash = hashlib.md5(address.encode("utf-8")).hexdigest()
                    try:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO geocode_jobs 
                            (address_hash, address_raw, provider, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            (
                                addr_hash,
                                address,
                                cfg.get("geocoding.provider", "nominatim_public"),
                                utc_now_iso(),
                                utc_now_iso()
                            )
                        )
                    except Exception as e:
                        logger.error(f"Error scheduling geocode {company_id}: {e}")

                processed_count += 1
            
            # Update cursor at the end of transaction
            conn.execute(
                """
                INSERT OR REPLACE INTO offreg_cursor (cursor_name, last_rowid, updated_at)
                VALUES ('main', ?, ?)
                """,
                (max_rowid, utc_now_iso())
            )
        
        logger.info(f"Processed {processed_count} leads. Cursor advanced to {max_rowid}.")
        return processed_count

def run_pipeline(batch_size: int = None):
    # Override config if CLI arg provided
    
    # Check status (only if looping, but run_pipeline is single batch usually)
    # However, the CLI loop calls this. So we should check here or in CLI.
    # Let's check here to be safe.
    status = get_system_status()
    if status in ("paused", "stopped"):
        return 0

    client = OffeneRegisterClient()
    if batch_size:
        client.batch_size = batch_size
        
    count = client.run_batch()
    return count
