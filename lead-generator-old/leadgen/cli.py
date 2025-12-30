import typer
import time
from typing import Optional
from pathlib import Path

from .db import init_db, get_db, set_system_status, get_db_path
from .pipeline.offreg import run_pipeline as run_offreg_pipeline
from .pipeline.osm import run_osm_pipeline
from .pipeline.geocode import run_geocoder
from .export import export_leads
from .dashboard import LeadGenDashboard

app = typer.Typer()
run_app = typer.Typer()
worker_app = typer.Typer()

app.add_typer(run_app, name="run")
app.add_typer(worker_app, name="worker")

@app.command()
def init():
    """Initialize the database."""
    init_db()
    typer.echo("Database initialized.")

@app.command()
def status():
    """Show system status."""
    init_db()
    with get_db() as conn:
        leads = conn.execute("SELECT COUNT(*) as c FROM lead_pool").fetchone()["c"]
        geo_pending = conn.execute("SELECT COUNT(*) as c FROM geocode_jobs WHERE status='pending'").fetchone()["c"]
        osm_pending = conn.execute("SELECT COUNT(*) as c FROM osm_tiles WHERE status='pending'").fetchone()["c"]
        offreg_cursor = conn.execute("SELECT last_rowid FROM offreg_cursor WHERE cursor_name='main'").fetchone()
        
    typer.echo(f"Leads collected: {leads}")
    typer.echo(f"Geocode backlog: {geo_pending}")
    typer.echo(f"OSM tiles pending: {osm_pending}")
    typer.echo(f"OffReg cursor: {offreg_cursor['last_rowid'] if offreg_cursor else 0}")

@app.command()
def export(
    format: str = typer.Option("csv", help="Format: csv or xlsx"),
    out: str = typer.Option("leads.csv", help="Output file path"),
):
    """Export leads to file."""
    export_leads(format, out)

@app.command()
def dashboard():
    """Launch the TUI Dashboard."""
    init_db()
    dash = LeadGenDashboard()
    dash.run()

@app.command()
def pause():
    """Pause all workers."""
    init_db()
    set_system_status("paused")
    print("System paused.")

@app.command()
def resume():
    """Resume all workers."""
    init_db()
    set_system_status("running")
    print("System resumed.")

@app.command()
def explore():
    """Launch Datasette web interface to explore the DB."""
    import subprocess
    db_path = get_db_path()
    print(f"Launching Datasette on http://127.0.0.1:8002 ...")
    subprocess.run(["datasette", str(db_path), "--host", "127.0.0.1", "--port", "8002"])

@app.command()
def web():
    """Launch the Web Mission Control interface."""
    from .server import start_server
    print("Launching Web UI on http://127.0.0.1:8000 ...")
    start_server()

# --- RUN COMMANDS ---

@run_app.command("offreg")
def run_offreg(
    batch_size: int = typer.Option(1000, help="Batch size for pagination"),
    loop: bool = typer.Option(False, help="Run continuously"),
    interval: int = typer.Option(60, help="Seconds between batches if looping"),
):
    """Fetch leads from OffeneRegister."""
    init_db()
    if loop:
        while True:
            c = run_offreg_pipeline(batch_size=batch_size)
            if c == 0:
                print(f"No more data. Sleeping {interval}s...")
                time.sleep(interval)
            else:
                time.sleep(1) # Short break
    else:
        run_offreg_pipeline(batch_size=batch_size)

@run_app.command("osm")
def run_osm(
    bbox: Optional[str] = typer.Option(None, help="BBox: min_lat,min_lon,max_lat,max_lon"),
    country: Optional[str] = typer.Option(None, help="Country code (e.g., DE) to seed"),
):
    """Fetch leads from OSM Overpass."""
    init_db()
    run_osm_pipeline(bbox=bbox, country=country)

# --- WORKER COMMANDS ---

@worker_app.command("geocode")
def worker_geocode(
    once: bool = typer.Option(False, help="Run once and exit if empty"),
):
    """Run the geocoding worker."""
    init_db()
    run_geocoder(once=once)

if __name__ == "__main__":
    app()
