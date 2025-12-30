
import pytest
from sqlmodel import Session, SQLModel, create_engine
from app.api import generator
from app.services.generator import GeneratorService, GeometryProcessor, OSMClient
from app.models import Tile, TileStatus, Batch, BatchStatus, BatchLead


from shapely.geometry import Polygon
import time
from unittest.mock import MagicMock

# --- Fixtures ---
@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session

@pytest.fixture(name="service")
def service_fixture(session):
    return GeneratorService(session)

# --- Tests ---

def test_geometry_area():
    gp = GeometryProcessor()
    # 10x10m square roughly
    # 0.0001 deg lat is approx 11m
    p = Polygon([(0,0), (0, 0.0001), (0.0001, 0.0001), (0.0001, 0)])
    area = gp.compute_area_m2(p)
    # Approx 11m * 11m * cos(lat) ~ 120 sqm
    assert area > 100
    assert area < 150

def test_seed_grid(service):
    service.seed_grid((48.1, 11.5, 48.2, 11.6))
    tiles = service.get_tiles()
    assert len(tiles) > 0
    t = tiles[0]
    assert t.status == TileStatus.new
    assert t.min_lat >= 48.1

def test_create_batch(service):
    service.seed_grid((48.1, 11.5, 48.2, 11.6))
    tile = service.get_tiles()[0]
    
    batch = service.create_batch(tile.id)
    assert batch.status == BatchStatus.queued
    assert batch.tile_id == tile.id
    assert batch.id is not None

def test_run_batch_mock(service):
    # Mock OSM
    service.osm.fetch_buildings = MagicMock(return_value=[
        {
            "source": "osm", 
            "source_id": "way/1", 
            "geometry": Polygon([(0,0), (0, 0.0001), (0.0001, 0.0001), (0.0001, 0)]), 
            "tags": {"name": "Test Building"}
        }
    ])
    
    # Setup
    service.seed_grid((48.1, 11.5, 48.2, 11.6))
    tile = service.get_tiles()[0]
    batch = service.create_batch(tile.id)
    
    # Run
    service.run_batch(batch.id)
    
    # Verify
    service.session.refresh(batch)
    assert batch.status == BatchStatus.ready
    
    stats = service.session.get(BatchLead, 1) # First lead (autoincrement ID 1?)
    # BatchLead ID is int, might be 1
    leads = service.session.exec(pytest.importorskip("sqlmodel").select(BatchLead)).all()
    assert len(leads) == 1
    assert leads[0].roof_size_m2 > 100
    assert leads[0].name == "Test Building"

