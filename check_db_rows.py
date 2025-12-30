from sqlmodel import Session, create_engine, select, text
from app.models import BatchLead, Tile, Batch

# Check the standard location
db_url = "sqlite:///backend/database.db"
engine = create_engine(db_url)

try:
    with Session(engine) as session:
        print(f"--- Checking {db_url} ---")
        tiles = session.exec(select(Tile)).all()
        batches = session.exec(select(Batch)).all()
        leads = session.exec(select(BatchLead)).all()
        print(f"Tiles: {len(tiles)}")
        print(f"Batches: {len(batches)}")
        print(f"BatchLeads: {len(leads)}")
except Exception as e:
    print(f"Error checking DB: {e}")
