from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Static, DataTable, Button, Label, Digits, Input
from textual.containers import Container, Horizontal, Vertical, Grid
from textual.reactive import reactive
from textual.validation import Number
from datetime import datetime
import time

from .db import init_db, get_db, get_system_status, set_system_status
from .pipeline.osm import TileManager

class StatusWidget(Static):
    status = reactive("Unknown")
    
    def render(self) -> str:
        return f"System Status: {self.status.upper()}"

class StatsWidget(Static):
    def compose(self) -> ComposeResult:
        with Horizontal(id="stats_container"):
             yield Vertical(
                 Label("Total Leads", classes="stat_label"),
                 Digits(id="total_leads", classes="stat_value"),
                 classes="stat_box"
             )
             yield Vertical(
                 Label("Geocode Queue", classes="stat_label"),
                 Digits(id="geo_queue", classes="stat_value"),
                 classes="stat_box"
             )
             yield Vertical(
                 Label("OSM Tiles Pending", classes="stat_label"),
                 Digits(id="osm_queue", classes="stat_value"),
                 classes="stat_box"
             )

class ControlPanel(Static):
    """Inputs to seed the queue."""
    def compose(self) -> ComposeResult:
        yield Label("Scrape Configuration (BBox Definition)", classes="section_title")
        yield Label("Enter coordinates to define a search area:", classes="help_text")
        
        with Grid(classes="input_grid"):
            yield Vertical(Label("Min Lat"), Input(placeholder="e.g. 48.0", id="in_min_lat", type="number"))
            yield Vertical(Label("Min Lon"), Input(placeholder="e.g. 11.3", id="in_min_lon", type="number"))
            yield Vertical(Label("Max Lat"), Input(placeholder="e.g. 48.2", id="in_max_lat", type="number"))
            yield Vertical(Label("Max Lon"), Input(placeholder="e.g. 11.8", id="in_max_lon", type="number"))
            
        with Horizontal(classes="btn_row"):
            yield Button("ADD TO QUEUE", variant="success", id="btn_seed")
            yield Button("CLEAR QUEUE", variant="error", id="btn_clear")

class TileTable(DataTable):
    pass

class LeadGenDashboard(App):
    CSS = """
    Screen {
        layout: vertical;
        overflow-y: auto;
    }
    
    /* Stats */
    #stats_container {
        height: 8;
        dock: top;
        margin-bottom: 1;
    }
    .stat_box {
        border: solid $accent;
        height: 100%;
        width: 1fr;
        align: center middle;
    }
    .stat_value {
        text-align: center;
        width: 100%;
    }
    
    /* Input Section */
    ControlPanel {
        height: auto;
        border: solid $secondary;
        margin: 1;
        padding: 1;
        background: $surface;
    }
    .section_title {
        text-style: bold;
        width: 100%;
        background: $primary;
        color: white;
        padding-left: 1;
    }
    .help_text {
        margin-bottom: 1;
        color: $text-muted;
    }
    
    .input_grid {
        layout: grid;
        grid-size: 4;
        grid-gutter: 1;
        height: auto;
        margin-bottom: 1;
    }
    
    /* Buttons */
    .btn_row {
        height: 5;
        width: 100%;
        align: center middle;
        background: $surface-darken-1;
    }
    Button {
        margin: 1 2;
        width: 30;
    }
    
    /* Status Bar */
    #status_bar {
        border-bottom: solid white;
        height: 3;
        background: $primary;
        color: white;
        content-align: center middle;
        text-style: bold;
    }
    .paused {
        background: $error;
    }
    """
    
    BINDINGS = [
        ("q", "quit", "Quit"), 
        ("p", "toggle_pause", "Pause/Resume"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield StatusWidget(id="status_bar")
        yield StatsWidget()
        yield ControlPanel()
        yield Label("  Recent Tile Activity", classes="section_title")
        yield TileTable()
        yield Footer()

    def on_mount(self):
        init_db()
        self.query_one(TileTable).add_columns("Tile ID", "Status", "Depth", "Last Error")
        self.set_interval(1, self.refresh_stats)
    
    def action_toggle_pause(self):
        current = get_system_status()
        new_status = "paused" if current == "running" else "running"
        set_system_status(new_status)
        self.refresh_stats()

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "btn_clear":
            self.action_clear_queue()
        elif event.button.id == "btn_seed":
            self.action_seed_bbox()

    def action_clear_queue(self):
        with get_db() as conn:
            conn.execute("DELETE FROM osm_tiles WHERE status='pending'")
        self.notify("Queue cleared!", severity="warning")
        self.refresh_stats()

    def action_seed_bbox(self):
        try:
            min_lat = float(self.query_one("#in_min_lat").value)
            min_lon = float(self.query_one("#in_min_lon").value)
            max_lat = float(self.query_one("#in_max_lat").value)
            max_lon = float(self.query_one("#in_max_lon").value)
            
            tm = TileManager()
            tm.seed_bbox(min_lat, min_lon, max_lat, max_lon)
            self.notify(f"Added tiles for {min_lat},{min_lon} -> {max_lat},{max_lon}")
            
        except ValueError:
            self.notify("Invalid Coordinates! Please enter numbers.", severity="error")
        except Exception as e:
            self.notify(f"Error: {e}", severity="error")

    def refresh_stats(self):
        # 1. Status
        status = get_system_status()
        bar = self.query_one(StatusWidget)
        bar.status = status
        if status == "paused":
            bar.add_class("paused")
        else:
            bar.remove_class("paused")

        # 2. DB Stats
        try:
            with get_db() as conn:
                total = conn.execute("SELECT COUNT(*) as c FROM lead_pool").fetchone()["c"]
                geo_pending = conn.execute("SELECT COUNT(*) as c FROM geocode_jobs WHERE status='pending'").fetchone()["c"]
                osm_pending = conn.execute("SELECT COUNT(*) as c FROM osm_tiles WHERE status='pending'").fetchone()["c"]
                
                # Tile details
                tiles = conn.execute("SELECT * FROM osm_tiles ORDER BY updated_at DESC LIMIT 10").fetchall()

            self.query_one("#total_leads", Digits).update(str(total))
            self.query_one("#geo_queue", Digits).update(str(geo_pending))
            self.query_one("#osm_queue", Digits).update(str(osm_pending))

            table = self.query_one(TileTable)
            current_rows = len(table.rows)
            # Full refresh is expensive for TUI flicker, but simplest for now. 
            # Ideally we diff, but row keying is tricky.
            table.clear()
            for t in tiles:
                err = t["last_error"] or ""
                if len(err) > 20: err = err[:20] + "..."
                table.add_row(str(t["tile_id"]), t["status"], str(t["depth"]), err)
        except Exception:
            pass

if __name__ == "__main__":
    app = LeadGenDashboard()
    app.run()
