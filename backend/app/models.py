from datetime import datetime
from typing import Optional, List
from sqlmodel import Field, SQLModel, UniqueConstraint, Column, JSON, Relationship
from enum import Enum
from datetime import datetime
from typing import Optional, List, Dict, Any

class SubstationProximity(str, Enum):
    sehr_schlecht = "sehr_schlecht"
    schlecht = "schlecht"
    okay = "okay"
    gut = "gut"
    sehr_gut = "sehr_gut"

class PvExisting(str, Enum):
    existing_storage = "existing_storage"
    existing_other = "existing_other"
    not_existing = "not_existing"
    unklar = "unklar"

class Status(str, Enum):
    offen = "offen"
    fertig = "fertig"

class ImportBatch(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    filename: str
    imported_at: datetime = Field(default_factory=datetime.utcnow)
    lead_count: int

class LeadBase(SQLModel):
    name: str = Field(index=True)
    lat: float
    lon: float
    address: Optional[str] = None
    state: Optional[str] = None
    phone: Optional[str] = None
    industry: Optional[str] = None
    
    # Qualification
    lead_types: List[str] = Field(default=[], sa_column=Column(JSON)) # V6: Multi-select
    roof_size_m2: Optional[float] = None
    roof_size_approved: bool = Field(default=False)
    storage_potential: bool = Field(default=False)
    website: Optional[str] = None
    substation_proximity: Optional[SubstationProximity] = None
    solar_potential_kwh_per_kwp: Optional[float] = None
    pv_existing: PvExisting = Field(default=PvExisting.unklar)
    status: Status = Field(default=Status.offen)
    score: int = Field(default=0, ge=0, le=100)
    notes: Optional[str] = Field(default="")
    import_batch_id: Optional[int] = Field(default=None, foreign_key="importbatch.id")

class Lead(LeadBase, table=True):
    __table_args__ = (
        UniqueConstraint("name", "address", name="unique_name_address"),
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class LeadCreate(LeadBase):
    pass

class LeadUpdate(SQLModel):
    name: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    address: Optional[str] = None
    state: Optional[str] = None
    phone: Optional[str] = None
    industry: Optional[str] = None
    lead_types: Optional[List[str]] = None # V6
    roof_size_m2: Optional[float] = None
    roof_size_approved: Optional[bool] = None
    storage_potential: Optional[bool] = None
    website: Optional[str] = None
    substation_proximity: Optional[SubstationProximity] = None
    solar_potential_kwh_per_kwp: Optional[float] = None
    pv_existing: Optional[PvExisting] = None
    status: Optional[Status] = None
    score: Optional[int] = None
    notes: Optional[str] = None

# --- Lead Generator Models ---

class AreaStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"

class TargetArea(SQLModel, table=True):
    """Represents a user-defined geographic area to scrape"""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str  # User-friendly name (e.g., "Kassel Region")
    min_lat: float
    min_lon: float
    max_lat: float
    max_lon: float
    status: AreaStatus = Field(default=AreaStatus.pending)
    total_tiles: int = 0
    processed_tiles: int = 0
    total_leads: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class TileStatus(str, Enum):
    new = "new"
    scraped = "scraped"
    in_progress = "in_progress"
    failed = "failed"

class Tile(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    area_id: Optional[int] = Field(default=None, foreign_key="targetarea.id")
    min_lat: float
    max_lat: float
    min_lon: float
    max_lon: float
    status: TileStatus = Field(default=TileStatus.new)
    scraped_at: Optional[datetime] = None
    scraped_by: Optional[str] = None # UUID of user
    last_batch_id: Optional[int] = None # For audit

class BatchStatus(str, Enum):
    queued = "queued"
    scraping = "scraping"
    ready = "ready"
    imported = "imported"
    cleared = "cleared"
    failed = "failed"

class Batch(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    tile_id: int = Field(foreign_key="tile.id")
    status: BatchStatus = Field(default=BatchStatus.queued)
    params: Dict[str, Any] = Field(default={}, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class BatchLead(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    batch_id: int = Field(foreign_key="batch.id")
    source: str = Field(default="osm")
    source_id: str
    name: Optional[str] = None
    address: Optional[str] = None
    lat: float
    lon: float
    roof_size_m2: Optional[float] = None
    score: Optional[float] = None
    
    # Detailed Attributes
    phone: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    email: Optional[str] = None
    
    data: Dict[str, Any] = Field(default={}, sa_column=Column(JSON)) # Store full tags/attributes
    created_at: datetime = Field(default_factory=datetime.utcnow)

class BatchStats(SQLModel, table=True):
    batch_id: int = Field(primary_key=True, foreign_key="batch.id")
    total_candidates: int = 0
    kept_candidates: int = 0
    roof_distribution: Dict[str, int] = Field(default={}, sa_column=Column(JSON))
    computed_at: datetime = Field(default_factory=datetime.utcnow)

