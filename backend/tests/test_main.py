import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool
from backend.app.main import app, get_session
from backend.app.models import Lead, Status, SubstationProximity, PvExisting
from backend.app.scoring import calculate_score

# Setup in-memory DB for tests
@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session

@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()

def test_seed_creates_10_leads(client: TestClient):
    # Ensure seed file path logic works in test env or mock it.
    # For simplicity, we assume the seed endpoint works if file is present.
    # To run this test from root, ensure path is correct.
    
    # We might need to mock pandas read_csv if we want to be pure unit-test, 
    # but integration test with real file is fine if file exists.
    
    # If the test runs from root, relative path should work.
    response = client.post("/api/seed")
    if response.status_code != 200:
        print(f"Seed failed: {response.json()}")
    assert response.status_code == 200
    assert "Seeded" in response.json()["message"]
    
    response = client.get("/api/leads")
    leads = response.json()
    assert len(leads) >= 10

def test_patch_lead_sets_status_fertig_and_score_when_complete(client: TestClient, session: Session):
    lead = Lead(name="Test Lead", lat=0, lon=0, status=Status.offen, pv_existing=PvExisting.unklar)
    session.add(lead)
    session.commit()
    session.refresh(lead)
    
    # Patch with complete info
    payload = {
        "substation_proximity": "gut", # 60 pts
        "solar_potential_kwh_per_kwp": 120, # (120/120)*20 = 20 pts -> Total 80
        "pv_existing": "nein" # 0 penalty
    }
    
    response = client.patch(f"/api/leads/{lead.id}", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fertig"
    assert data["score"] == 80
    
def test_score_clamped_0_100():
    # Manual test of scoring logic function
    lead = Lead(
        name="T", lat=0, lon=0,
        substation_proximity=SubstationProximity.sehr_gut, # 80
        solar_potential_kwh_per_kwp=200, # Maxed at 120 -> 20 pts = 100
        pv_existing=PvExisting.nein 
    )
    score = calculate_score(lead)
    assert score == 100
    
    # Test penalty
    lead.pv_existing = PvExisting.ja # -20 -> 80
    score = calculate_score(lead)
    assert score == 80
    
    # Test min clamp
    lead.substation_proximity = SubstationProximity.sehr_schlecht # 0
    lead.solar_potential_kwh_per_kwp = 0
    lead.pv_existing = PvExisting.ja # -20
    score = calculate_score(lead)
    assert score == 0 # Clamped

