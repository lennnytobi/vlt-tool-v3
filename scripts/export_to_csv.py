import sys
import os
import csv
import logging

# Add backend to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'backend'))

from sqlmodel import Session, create_engine, select
from app.models import BatchLead

# Config
DB_URL = "sqlite:///backend/database.db"
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "leads_export.csv")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("exporter")

def main():
    logger.info("Starting Export...")
    engine = create_engine(DB_URL)
    
    with Session(engine) as session:
        leads = session.exec(select(BatchLead)).all()
        logger.info(f"Found {len(leads)} leads.")
        
        if not leads:
            return

        # Get field names from SQLModel
        field_names = list(leads[0].model_dump().keys())
        
        with open(OUTPUT_FILE, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=field_names)
            writer.writeheader()
            for lead in leads:
                # Handle dictionary field 'data' if present, maybe exclude it or leave it as string
                lead_dict = lead.model_dump()
                # flatten data? or just leave as json string
                writer.writerow(lead_dict)
        
        logger.info(f"Exported to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
