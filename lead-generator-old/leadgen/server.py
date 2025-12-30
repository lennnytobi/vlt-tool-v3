from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import uvicorn

from .db import init_db, get_db, get_system_status, set_system_status
from .pipeline.osm import TileManager

app = FastAPI()


# HTML Template with JS Polling
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LeadGen Mission Control</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script>
        async function updateStats() {
            try {
                const response = await fetch('/api/stats');
                if (!response.ok) throw new Error("Network response was not ok");
                const data = await response.json();
                
                // Update Status
                const statusSpan = document.getElementById('status-span');
                if (statusSpan) {
                    statusSpan.textContent = (data.status || 'UNKNOWN').toUpperCase();
                    statusSpan.className = "font-bold " + (data.status === 'running' ? 'text-green-600' : 'text-red-600');
                }
                
                // Update Buttons
                const btnPause = document.getElementById('btn-pause');
                const btnResume = document.getElementById('btn-resume');
                if (data.status === 'running') {
                    if (btnPause) btnPause.classList.remove('hidden');
                    if (btnResume) btnResume.classList.add('hidden');
                } else {
                    if (btnPause) btnPause.classList.add('hidden');
                    if (btnResume) btnResume.classList.remove('hidden');
                }

                // Update Counts
                const leadsEl = document.getElementById('leads-count');
                if (leadsEl) leadsEl.textContent = data.stats.leads;
                
                const osmEl = document.getElementById('osm-count');
                if (osmEl) osmEl.textContent = data.stats.osm_pending;

                const geoEl = document.getElementById('geo-count');
                if (geoEl) geoEl.textContent = data.stats.geo_pending;

                // Update Activity Table
                const tbody = document.getElementById('activity-body');
                if (tbody && data.activity) {
                    tbody.innerHTML = '';
                    data.activity.forEach(tile => {
                        const tr = document.createElement('tr');
                        tr.className = "border-b last:border-0 hover:bg-gray-50";
                        
                        let bgClass = "bg-red-100 text-red-800";
                        if (tile.status === 'done') bgClass = "bg-green-100 text-green-800";
                        else if (tile.status === 'pending') bgClass = "bg-yellow-100 text-yellow-800";
                        else if (tile.status === 'processing') bgClass = "bg-blue-100 text-blue-800 animate-pulse";
                        
                        // Handle potential null/undefined
                        const leads = (tile.status === 'done' && tile.leads_found !== undefined && tile.leads_found !== null) ? tile.leads_found : '-';
                        const updated = tile.updated_at || 'Just Now';

                        tr.innerHTML = `
                            <td class="py-2">${tile.tile_id}</td>
                            <td class="py-2"><span class="px-2 py-1 rounded text-xs font-bold ${bgClass}">${tile.status}</span></td>
                            <td class="py-2">${tile.depth}</td>
                            <td class="py-2 font-mono font-bold text-blue-600">${leads}</td>
                            <td class="py-2 text-gray-500 text-sm">${updated}</td>
                        `;
                        tbody.appendChild(tr);
                    });
                }

            } catch (e) {
                console.error("Polling error:", e);
            }
        }
        
        // Direct Add from CSV string
        async function quickAddFromCSV() {
            const input = document.getElementById('bbox-csv').value;
            if (!input) return;
            
            const btn = document.querySelector('button[onclick="quickAddFromCSV()"]');
            const originalText = btn.textContent;
            btn.textContent = "⏳ Parsing...";
            
            try {
                // Cleanup input: remove quotes (single and double), replace common separators with spaces
                // Using explicit double backslash for standard python string compatibility
                let cleaned = input.replace(new RegExp("['\"]", "g"), '').replace(new RegExp("[,;]", "g"), ' ');
                
                // Split by whitespace
                const parts = cleaned.trim().split(new RegExp("\\\\s+")).filter(s => s.length > 0);
                
                console.log("Parsed parts:", parts);

                if (parts.length === 4) {
                    btn.textContent = "🚀 Sending...";
                    
                    const formData = new FormData();
                    formData.append('min_lat', parts[0]);
                    formData.append('min_lon', parts[1]);
                    formData.append('max_lat', parts[2]);
                    formData.append('max_lon', parts[3]);
                    
                    const response = await fetch('/seed', {
                        method: 'POST',
                        body: formData
                    });
                    
                    if (response.ok) {
                        btn.textContent = "✅ Added!";
                        btn.className = "bg-green-600 text-white font-bold py-1 px-3 rounded text-sm transition-all";
                        setTimeout(() => {
                            window.location.reload();
                        }, 800);
                    } else {
                        throw new Error("Server error");
                    }
                } else {
                    alert(`Found ${parts.length} values. Format must be: min_lat, min_lon, max_lat, max_lon`);
                    btn.textContent = originalText;
                }
            } catch (e) {
                console.error(e);
                alert("Error adding to queue: " + e.message);
                btn.textContent = originalText;
            }
        }

        setInterval(updateStats, 2000);
        // Run once on load
        window.onload = updateStats;
    </script>
</head>
<body class="bg-gray-100 font-sans p-6 text-gray-800">
    <div class="max-w-4xl mx-auto space-y-6">
        <!-- Header -->
        <div class="flex justify-between items-center bg-white p-6 rounded-lg shadow">
            <div>
                <h1 class="text-2xl font-bold">LeadGen Mission Control</h1>
                <p class="text-gray-500">System Status: 
                    <span id="status-span" class="font-bold {{ 'text-green-600' if status == 'running' else 'text-red-600' }}">
                        {{ status.upper() }}
                    </span>
                </p>
            </div>
            <div class="space-x-2">
                <form action="/control/pause" method="post" class="inline {{ 'hidden' if status != 'running' else '' }}" id="btn-pause">
                    <button class="bg-yellow-500 hover:bg-yellow-600 text-white font-bold py-2 px-4 rounded shadow-sm">PAUSE</button>
                </form>
                <form action="/control/resume" method="post" class="inline {{ 'hidden' if status == 'running' else '' }}" id="btn-resume">
                    <button class="bg-green-500 hover:bg-green-600 text-white font-bold py-2 px-4 rounded shadow-sm">RESUME</button>
                </form>
                <a href="http://127.0.0.1:8002" target="_blank" class="bg-blue-600 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded inline-block shadow-sm">EXPLORE DATA</a>
            </div>
        </div>

        <!-- Stats Grid -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div class="bg-white p-6 rounded-lg shadow text-center border-t-4 border-blue-500">
                <h3 class="text-gray-500 text-sm uppercase tracking-wide">Total Leads</h3>
                <p id="leads-count" class="text-4xl font-bold text-gray-800">{{ stats.leads }}</p>
            </div>
            <div class="bg-white p-6 rounded-lg shadow text-center border-t-4 border-red-500">
                <h3 class="text-gray-500 text-sm uppercase tracking-wide">OSM Pending</h3>
                <p id="osm-count" class="text-4xl font-bold {{ 'text-red-600' if stats.osm_pending > 0 else 'text-gray-800' }}">{{ stats.osm_pending }}</p>
            </div>
            <div class="bg-white p-6 rounded-lg shadow text-center border-t-4 border-yellow-500">
                <h3 class="text-gray-500 text-sm uppercase tracking-wide">Geocode Queue</h3>
                <p id="geo-count" class="text-4xl font-bold {{ 'text-yellow-600' if stats.geo_pending > 0 else 'text-gray-800' }}">{{ stats.geo_pending }}</p>
            </div>
        </div>

        <!-- Scrape Config -->
        <div class="bg-white p-6 rounded-lg shadow">
            <h2 class="text-xl font-bold mb-4 flex items-center gap-2">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"></path><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"></path></svg>
                Target Area (OSM)
            </h2>
            
            <!-- CSV Fast Input -->
            <div class="mb-4 bg-gray-50 p-4 rounded border border-gray-200">
                <label class="block text-xs font-bold text-gray-500 uppercase mb-1">Quick Add (Lat, Lon, Lat, Lon)</label>
                <div class="flex gap-2">
                    <input id="bbox-csv" type="text" placeholder="48.1, 11.2, 48.3, 11.4" class="flex-1 border p-2 rounded text-sm font-mono focus:ring-2 focus:ring-blue-500 outline-none">
                    <button type="button" onclick="quickAddFromCSV()" class="bg-blue-600 hover:bg-blue-700 text-white font-bold py-1 px-4 rounded text-sm shadow-sm transition-colors">Quick Add</button>
                </div>
            </div>

            <form action="/seed" method="post" class="space-y-4">
                <div class="grid grid-cols-2 gap-4">
                    <div><label class="block text-xs font-bold text-gray-500 uppercase">Min Lat</label><input name="min_lat" type="number" step="any" placeholder="48.0" required class="w-full border p-2 rounded"></div>
                    <div><label class="block text-xs font-bold text-gray-500 uppercase">Min Lon</label><input name="min_lon" type="number" step="any" placeholder="11.3" required class="w-full border p-2 rounded"></div>
                    <div><label class="block text-xs font-bold text-gray-500 uppercase">Max Lat</label><input name="max_lat" type="number" step="any" placeholder="48.2" required class="w-full border p-2 rounded"></div>
                    <div><label class="block text-xs font-bold text-gray-500 uppercase">Max Lon</label><input name="max_lon" type="number" step="any" placeholder="11.8" required class="w-full border p-2 rounded"></div>
                </div>
                <div class="flex justify-between items-center pt-2">
                    <button type="submit" class="bg-indigo-600 hover:bg-indigo-700 text-white font-bold py-2 px-6 rounded shadow">
                        ADD TO QUEUE
                    </button>
                    <button type="submit" formaction="/clear_queue" class="text-red-500 hover:text-red-700 text-sm font-semibold hover:underline">
                        Empty Queue
                    </button>
                </div>
            </form>
        </div>

        <!-- Recent Activity -->
        <div class="bg-white p-6 rounded-lg shadow">
            <h2 class="text-xl font-bold mb-4">Live Activity / Queue</h2>
            <div class="overflow-x-auto">
                <table class="w-full text-left">
                    <thead><tr class="border-b text-sm text-gray-500 uppercase"><th class="pb-2">Tile ID</th><th class="pb-2">Status</th><th class="pb-2">Depth</th><th class="pb-2">Leads</th><th class="pb-2">Updated</th></tr></thead>
                    <tbody id="activity-body">
                        {% for tile in activity %}
                        <tr class="border-b last:border-0 hover:bg-gray-50">
                            <td class="py-2">{{ tile.tile_id }}</td>
                            <td class="py-2">
                                <span class="px-2 py-1 rounded text-xs font-bold
                                    {{ 'bg-green-100 text-green-800' if tile.status == 'done' else 
                                       'bg-yellow-100 text-yellow-800' if tile.status == 'pending' else 
                                       'bg-blue-100 text-blue-800 animate-pulse' if tile.status == 'processing' else
                                       'bg-red-100 text-red-800' }}">
                                    {{ tile.status }}
                                </span>
                            </td>
                            <td class="py-2">{{ tile.depth }}</td>
                            <td class="py-2 font-mono font-bold text-blue-600">
                                {{ tile.leads_found if tile.status == 'done' else '-' }}
                            </td>
                            <td class="py-2 text-gray-400 text-xs">{{ tile.updated_at or 'Just Now' }}</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
            {% if not activity %}
            <p class="text-center text-gray-400 italic py-4">No recent activity.</p>
            {% endif %}
        </div>

        <!-- Danger Zone (Bottom & Smaller) -->
         <div class="mt-8 pt-6 border-t border-gray-200">
             <div class="flex items-center justify-between opacity-75 hover:opacity-100 transition-opacity">
                <div>
                    <h3 class="text-xs font-bold text-red-600 uppercase">Danger Zone</h3>
                    <p class="text-xs text-gray-400">Irreversible: Wipes entire database.</p>
                </div>
                <form action="/factory_reset" method="post" onsubmit="return confirm('WARNING: This will delete ALL leads and settings. Are you completely sure?');">
                    <button class="bg-white border border-red-200 hover:bg-red-50 text-red-600 text-xs font-bold py-1 px-3 rounded">
                        FACTORY RESET
                    </button>
                </form>
             </div>
        </div>
    </div>
</body>
</html>
"""

from jinja2 import Template
from .db import nuclear_reset

# ... (Previous endpoints)

@app.post("/factory_reset")
async def factory_reset():
    nuclear_reset()
    return RedirectResponse(url="/", status_code=303)


@app.get("/api/stats")
async def get_stats():
    init_db()
    with get_db() as conn:
        status = get_system_status()
        leads = conn.execute("SELECT COUNT(*) as c FROM lead_pool").fetchone()["c"]
        geo_pending = conn.execute("SELECT COUNT(*) as c FROM geocode_jobs WHERE status='pending'").fetchone()["c"]
        osm_pending = conn.execute("SELECT COUNT(*) as c FROM osm_tiles WHERE status='pending'").fetchone()["c"]
        # Modified Query: Prioritize Pending/Processing, then sort by updated_at
        query = """
            SELECT * FROM osm_tiles 
            ORDER BY 
                CASE 
                    WHEN status IN ('processing', 'pending') THEN 0 
                    ELSE 1 
                END,
                updated_at DESC 
            LIMIT 10
        """
        activity = [dict(r) for r in conn.execute(query).fetchall()]
    
    return {
        "status": status,
        "stats": {
            "leads": leads,
            "geo_pending": geo_pending,
            "osm_pending": osm_pending
        },
        "activity": activity
    }

@app.get("/", response_class=HTMLResponse)
async def home():
    init_db()
    with get_db() as conn:
        status = get_system_status()
        leads = conn.execute("SELECT COUNT(*) as c FROM lead_pool").fetchone()["c"]
        geo_pending = conn.execute("SELECT COUNT(*) as c FROM geocode_jobs WHERE status='pending'").fetchone()["c"]
        osm_pending = conn.execute("SELECT COUNT(*) as c FROM osm_tiles WHERE status='pending'").fetchone()["c"]
        # Same query as API for consistency
        query = """
            SELECT * FROM osm_tiles 
            ORDER BY 
                CASE 
                    WHEN status IN ('processing', 'pending') THEN 0 
                    ELSE 1 
                END,
                updated_at DESC 
            LIMIT 10
        """
        activity = conn.execute(query).fetchall()
    
    t = Template(HTML_TEMPLATE)
    return t.render(
        status=status,
        stats={"leads": leads, "geo_pending": geo_pending, "osm_pending": osm_pending},
        activity=activity
    )

@app.post("/control/pause")
async def pause():
    set_system_status("paused")
    return RedirectResponse(url="/", status_code=303)

@app.post("/control/resume")
async def resume():
    set_system_status("running")
    return RedirectResponse(url="/", status_code=303)

@app.post("/clear_queue")
async def clear_queue():
    with get_db() as conn:
        conn.execute("DELETE FROM osm_tiles WHERE status='pending'")
    return RedirectResponse(url="/", status_code=303)

@app.post("/seed")
async def seed(
    min_lat: float = Form(...),
    min_lon: float = Form(...),
    max_lat: float = Form(...),
    max_lon: float = Form(...)
):
    try:
        tm = TileManager()
        tm.seed_bbox(min_lat, min_lon, max_lat, max_lon)
    except Exception as e:
        print(f"Error seeding: {e}")
    return RedirectResponse(url="/", status_code=303)

def start_server():
    uvicorn.run(app, host="127.0.0.1", port=8000)
