import sys
import os
from sqlmodel import Session, select

# Add backend to path
backend_dir = os.path.join(os.path.dirname(__file__), '..', 'backend')
sys.path.append(backend_dir)

# Change CWD to backend so sqlite "database.db" resolves correctly (it is relative in database.py)
os.chdir(backend_dir)

from app.database import engine
from app.models import Lead, BatchLead
from app.scoring import calculate_score

def rescore_all_leads():
    with Session(engine) as session:
        # 1. Update Lead table
        leads = session.exec(select(Lead)).all()
        print(f"Rescoring {len(leads)} leads in 'Lead' table...")
        
        count_lead = 0
        for lead in leads:
            # calculate_score expects an object with .roof_size_m2 and .phone
            old_score = lead.score
            new_score = calculate_score(lead)
            
            if old_score != new_score:
                lead.score = new_score
                session.add(lead)
                count_lead += 1
        
        # 2. Update BatchLead table
        batch_leads = session.exec(select(BatchLead)).all()
        print(f"Rescoring {len(batch_leads)} leads in 'BatchLead' table...")
        
        count_batch = 0
        for b_lead in batch_leads:
            # BatchLead has same fields roof_size_m2 and phone, so calculate_score works if duck-typed or we cast
            # calculate_score signature says lead: Lead, but python doesn't enforce it at runtime.
            # However, calculate_score accesses sub-attributes like 'substation_proximity' which BatchLead might NOT have.
            # Let's check calculate_score implementation I just wrote.
            # My current calculate_score only uses .roof_size_m2 and .phone
            # So it is safe to re-use.
            
            old_score = b_lead.score
            new_score = calculate_score(b_lead)
            
            if old_score != new_score:
                b_lead.score = float(new_score) # BatchLead.score is Optional[float]
                session.add(b_lead)
                count_batch += 1
        
        session.commit()
        print(f"Updated scores for {count_lead} Leads and {count_batch} BatchLeads.")

if __name__ == "__main__":
    rescore_all_leads()
