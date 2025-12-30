import sys
import os
from sqlmodel import Session, select

# Add backend to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app.database import engine
from app.models import Lead

def inspect_leads():
    with Session(engine) as session:
        leads = session.exec(select(Lead)).all()
        print(f"Total leads: {len(leads)}")
        
        for lead in leads[:10]:
            print(f"Name: {lead.name}, Roof: {lead.roof_size_m2}, Phone: {lead.phone}, Score: {lead.score}")

if __name__ == "__main__":
    inspect_leads()
