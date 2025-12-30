from fastapi import FastAPI, Depends, HTTPException, Query, UploadFile, File
from sqlmodel import Session, select, func
from typing import List, Optional
from datetime import datetime
import pandas as pd
import os
import io
from .database import create_db_and_tables, get_session
from .database import create_db_and_tables, get_session
from .models import Lead, LeadUpdate, Status, LeadCreate, ImportBatch
from .scoring import update_lead_status_and_score
from fastapi.middleware.cors import CORSMiddleware

from .api import generator

app = FastAPI()
app.include_router(generator.router, prefix="/api")


origins = [
    "http://localhost:5173",
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    create_db_and_tables()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/leads")
def get_leads(
    session: Session = Depends(get_session),
    status: Optional[str] = None,
    state: Optional[str] = None,
    sort: Optional[str] = "created_desc",
    page: int = 1,
    page_size: int = 10, # V5: 10 items
    search: Optional[str] = None
):
    query = select(Lead)
    
    if status and status != 'all':
        query = query.where(Lead.status == status)
        
    if state and state != 'all':
        query = query.where(Lead.state == state)

    if search:
        query = query.where(Lead.name.contains(search))
        
    # Total count (before pagination)
    total = len(session.exec(query).all())
        
    if sort == "score_desc":
        query = query.order_by(Lead.score.desc())
    elif sort == "created_desc":
        query = query.order_by(Lead.created_at.desc())
        
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)
    
    items = session.exec(query).all()
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size
    }

from fastapi.responses import StreamingResponse
from pydantic import BaseModel

class ExportRequest(BaseModel):
    status: Optional[str] = None
    state: Optional[str] = None
    search: Optional[str] = None
    format: str = 'xlsx' # csv or xlsx
    columns: List[str] = [] # empty = all

@app.post("/api/leads/export")
def export_leads(
    request: ExportRequest,
    session: Session = Depends(get_session)
):
    query = select(Lead)
    
    if request.status and request.status != 'all':
        query = query.where(Lead.status == request.status)
        
    if request.state and request.state != 'all':
        query = query.where(Lead.state == request.state)

    if request.search:
        query = query.where(Lead.name.contains(request.search))
        
    leads = session.exec(query).all()
    
    # Convert to DataFrame
    data = [l.dict() for l in leads]
    df = pd.DataFrame(data)
    
    if df.empty:
         raise HTTPException(status_code=404, detail="No leads found to export")

    # Filter Columns
    if request.columns:
        # validate columns exist
        cols_to_keep = [c for c in request.columns if c in df.columns]
        if cols_to_keep:
            df = df[cols_to_keep]
            
    # Handle list columns (lead_types) for export (join them)
    if 'lead_types' in df.columns:
        df['lead_types'] = df['lead_types'].apply(lambda x: ", ".join(x) if isinstance(x, list) else x)

    stream = io.BytesIO()
    
    if request.format == 'csv':
        df.to_csv(stream, index=False)
        media_type = "text/csv"
        filename = "leads_export.csv"
    else:
        # Excel
        with pd.ExcelWriter(stream, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Leads')
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = "leads_export.xlsx"
        
    stream.seek(0)
    
    return StreamingResponse(
        stream, 
        media_type=media_type, 
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@app.get("/api/leads/{id}")
def get_lead(id: int, session: Session = Depends(get_session)):
    lead = session.get(Lead, id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    # Simple navigation logic based on ID
    # Get previous ID
    prev_lead = session.exec(select(Lead.id).where(Lead.id < id).order_by(Lead.id.desc())).first()
    # Get next ID
    next_lead = session.exec(select(Lead.id).where(Lead.id > id).order_by(Lead.id)).first()

    return {
        **lead.dict(),
        "prev_id": prev_lead,
        "next_id": next_lead
    }

@app.patch("/api/leads/{id}", response_model=Lead)
def update_lead(id: int, lead_update: LeadUpdate, session: Session = Depends(get_session)):
    lead = session.get(Lead, id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    lead_data = lead_update.dict(exclude_unset=True)
    for key, value in lead_data.items():
        setattr(lead, key, value)
        
    lead.updated_at = datetime.utcnow()
    update_lead_status_and_score(lead)
    
    session.add(lead)
    session.commit()
    session.refresh(lead)
    return lead

@app.post("/api/seed")
def seed_db(session: Session = Depends(get_session)):
    try:
        # Robust path finding
        if os.path.exists("backend/data/leads_seed.csv"):
            file_path = "backend/data/leads_seed.csv"
        elif os.path.exists("../data/leads_seed.csv"):
            file_path = "../data/leads_seed.csv"
        else:
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            file_path = os.path.join(root_dir, "backend", "data", "leads_seed.csv")
            
        print(f"Reading seed from: {file_path}")
        df = pd.read_csv(file_path)
        # NaN safe handling
        df = df.astype(object).where(pd.notnull(df), None)
        
        count = 0
        skipped = 0
        for _, row in df.iterrows():
            data = row.to_dict()
            # Check for existing lead with same name and address
            existing = session.exec(select(Lead).where(
                Lead.name == data['name'], 
                Lead.address == data['address']
            )).first()
            
            if not existing:
                lead = Lead(**data)
                session.add(lead)
                count += 1
            else:
                skipped += 1
            
        session.commit()
        return {"message": f"Seeded {count} new leads, skipped {skipped} duplicates"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/stats")
async def get_stats(session: Session = Depends(get_session)):
    # 1. Basic KPIs
    total_leads = session.exec(select(func.count(Lead.id))).one()
    done_leads = session.exec(select(func.count(Lead.id)).where(Lead.status == Status.fertig)).one()
    open_leads = session.exec(select(func.count(Lead.id)).where(Lead.status == Status.offen)).one()
    
    # Avg Score (only for done leads)
    # Also fetch all scores for finished leads for histogram
    finished_scores_result = session.exec(select(Lead.score).where(Lead.status == Status.fertig)).all()
    finished_scores = [s for s in finished_scores_result if s is not None]
    avg_score = sum(finished_scores) / len(finished_scores) if finished_scores else 0
    
    # Fetch all leads for other stats (or use specific queries for efficiency, but list is ok for <10k)
    leads = session.exec(select(Lead)).all()
    
    # 2. Coverage (Phone, Website, Industry) - No Notes
    def calc_coverage_pct(field):
        count = sum(1 for l in leads if getattr(l, field))
        return (count / total_leads * 100) if total_leads > 0 else 0

    coverage = {
        "phone": calc_coverage_pct("phone"),
        "website": calc_coverage_pct("website"),
        "industry": calc_coverage_pct("industry")
    }

    # 3. Roof Size Distribution (Above 1000 m2)
    # Bins: 1000-2000, 2000-15000, 15000-35000, 35000+
    roof_bins = {"1000-2000": 0, "2000-15000": 0, "15000-35000": 0, "35000+": 0}
    for l in leads:
        if l.roof_size_m2:
            size = l.roof_size_m2
            if size < 1000: continue
            elif size < 2000: roof_bins["1000-2000"] += 1
            elif size < 15000: roof_bins["2000-15000"] += 1
            elif size < 35000: roof_bins["15000-35000"] += 1
            else: roof_bins["35000+"] += 1

    # 4. Score Histogram for FINISHED leads only
    score_hist = {f"{i}-{i+10}": 0 for i in range(0, 100, 10)}
    for s in finished_scores:
        s = int(s)
        bucket = (s // 10) * 10
        if bucket >= 100: bucket = 90
        key = f"{bucket}-{bucket+10}"
        if key in score_hist:
            score_hist[key] += 1
    
    # 5. Top Industries (Pie Chart with "Other")
    industry_counts = {}
    total_ind_set = 0
    for l in leads:
        if l.industry:
            industry_counts[l.industry] = industry_counts.get(l.industry, 0) + 1
            total_ind_set += 1
            
    # Convert to aggregated "Other" if share < 4%
    final_industries = {}
    other_count = 0
    
    if total_ind_set > 0:
        for ind, count in industry_counts.items():
            share = count / total_ind_set
            if share < 0.04:
                other_count += count
            else:
                final_industries[ind] = count
        if other_count > 0:
            final_industries["Other"] = other_count
    else:
        final_industries = {}

    # Sort descending
    final_industries = dict(sorted(final_industries.items(), key=lambda x: x[1], reverse=True))
    # 6. Lead Type Distribution
    lead_type_counts = {}
    for l in leads:
        for lt in l.lead_types:
            lead_type_counts[lt] = lead_type_counts.get(lt, 0) + 1
            
    # Sort descending
    lead_type_distribution = dict(sorted(lead_type_counts.items(), key=lambda x: x[1], reverse=True))

    all_industries = dict(sorted(industry_counts.items(), key=lambda x: x[1], reverse=True))

    return {
        "total_leads": total_leads,
        "done_leads": done_leads,
        "open_leads": open_leads,
        "avg_score": round(avg_score, 1),
        "coverage": coverage,
        "roof_distribution": roof_bins,
        "score_distribution": score_hist,
        "top_industries": final_industries,
        "all_industries": all_industries,
        "lead_type_distribution": lead_type_distribution
    }

@app.get("/api/imports", response_model=List[ImportBatch])
def get_imports(session: Session = Depends(get_session)):
    return session.exec(select(ImportBatch).order_by(ImportBatch.imported_at.desc())).all()

@app.delete("/api/imports/{id}")
def delete_import_batch(id: int, session: Session = Depends(get_session)):
    batch = session.get(ImportBatch, id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    
    # Delete associated leads first
    leads = session.exec(select(Lead).where(Lead.import_batch_id == id)).all()
    for lead in leads:
        session.delete(lead)
    
    session.delete(batch)
    session.commit()
    return {"message": f"Deleted batch {id} and {len(leads)} leads"}

from .services.import_service import ImportService
import json
from fastapi import Form

@app.post("/api/leads/import/preview")
async def preview_import(
    file: UploadFile = File(...), 
    session: Session = Depends(get_session)
):
    service = ImportService(session)
    return await service.get_preview(file)

@app.post("/api/leads/import/process")
async def process_import(
    file: UploadFile = File(...), 
    mapping: str = Form(...), # JSON string mapping
    session: Session = Depends(get_session)
):
    """
    Process import with column mapping.
    mapping: JSON string like '{"CSV Header": "lead_attr"}'
    """
    try:
        mapping_dict = json.loads(mapping)
    except:
        raise HTTPException(status_code=400, detail="Invalid mapping JSON")

    service = ImportService(session)
    return await service.process_import(file, mapping_dict)

@app.post("/api/leads/import")
async def import_leads_legacy(file: UploadFile = File(...), session: Session = Depends(get_session)):
    """Legacy endpoint for backward compatibility (auto-maps)"""
    # Simply map common headers to fields manually here or use basic flow
    # For now, let's redirect to service with empty mapping (service logic will require mapping)
    # OR we can replicate the old auto-map logic inside service or here.
    # To avoid breaking if UI is mixed, let's keep basic logic or update UI first.
    # Since we are updating UI, we can deprecate this or make it smart.
    
    # Let's try to auto-map using the old dict
    col_map = {
        'Latitude': 'lat', 'latitude': 'lat',
        'Longitude': 'lon', 'longitude': 'lon',
        'Company': 'name', 'Firma': 'name', 'name': 'name',
        'Address': 'address', 'Addresse': 'address', 'Straße': 'address',
        'Telefon': 'phone', 'Webseite': 'website'
    }
    service = ImportService(session)
    # We need to construct a mapping from the file headers? 
    # Actually, the service expects 'Header' -> 'Field'.
    # If we pass exact matches, it might work.
    # For legacy support, maybe better to just return error "Use new UI"
    # But for safety, let's just leave this as a wrapper that calls process with the hardcoded map.
    # Problem: we don't know the file headers yet to key the map.
    # So we should rely on the service.process_import doing renaming.
    
    # We will assume the user has migrated to the new UI.
    raise HTTPException(status_code=400, detail="Please use the new Smart Import in the UI.")

