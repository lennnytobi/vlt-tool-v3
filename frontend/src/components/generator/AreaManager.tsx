import { useEffect, useState } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom';

interface TargetArea {
    id: number;
    name: string;
    min_lat: number;
    max_lat: number;
    min_lon: number;
    max_lon: number;
    status: string;
    total_tiles: number;
    processed_tiles: number;
    total_leads: number;
    created_at: string;
    updated_at: string;
}

export default function AreaManager() {
    const [areas, setAreas] = useState<TargetArea[]>([]);
    const [bboxInput, setBboxInput] = useState("51.139910,9.405438,51.320090,9.694562");
    const [nameInput, setNameInput] = useState("");
    const [loading, setLoading] = useState(false);
    const navigate = useNavigate();

    useEffect(() => {
        fetchAreas();
    }, []);

    const fetchAreas = async () => {
        try {
            const res = await axios.get("/api/generator/areas");
            setAreas(res.data);
        } catch (error) {
            console.error("Failed to fetch areas:", error);
        }
    };

    const handleCreateArea = async () => {
        setLoading(true);
        try {
            await axios.post("/api/generator/areas", null, {
                params: {
                    bbox: bboxInput,
                    name: nameInput || undefined
                }
            });
            await fetchAreas();
            setNameInput("");
            alert("Area created successfully!");
        } catch (error: any) {
            alert("Failed to create area: " + (error.response?.data?.detail || error.message));
        } finally {
            setLoading(false);
        }
    };

    const handleProcessArea = async (areaId: number) => {
        if (!confirm("Process all tiles in this area? This will start scraping immediately.")) return;

        setLoading(true);
        try {
            await axios.post(`/api/generator/areas/${areaId}/process`);
            alert("Area processing started! Tiles will be scraped in the background.");
            await fetchAreas();
            await fetchAreas();
        } catch (error: any) {
            alert("Failed to process area: " + (error.response?.data?.detail || error.message));
        } finally {
            setLoading(false);
        }
    };

    const handleDeleteArea = async (areaId: number) => {
        if (!confirm("Delete this area and all its tiles/batches? This cannot be undone!")) return;

        try {
            await axios.delete(`/api/generator/areas/${areaId}`);
            await fetchAreas();
            alert("Area deleted successfully");
            alert("Area deleted successfully");
        } catch (error: any) {
            alert("Failed to delete area: " + (error.response?.data?.detail || error.message));
        }
    };

    const getStatusColor = (status: string) => {
        switch (status) {
            case "pending": return "bg-gray-100 text-gray-800";
            case "processing": return "bg-blue-100 text-blue-800";
            case "completed": return "bg-green-100 text-green-800";
            case "failed": return "bg-red-100 text-red-800";
            default: return "bg-gray-100 text-gray-800";
        }
    };

    return (
        <div className="space-y-6">
            <div className="bg-white border rounded-lg p-4">
                <h3 className="font-semibold mb-3">Create New Area</h3>
                <div className="space-y-3">
                    <div>
                        <label className="block text-sm font-medium mb-1">Area Name (Optional)</label>
                        <input
                            type="text"
                            value={nameInput}
                            onChange={(e) => setNameInput(e.target.value)}
                            placeholder="e.g., Kassel Region"
                            className="w-full border rounded px-3 py-2 text-sm"
                        />
                    </div>
                    <div>
                        <label className="block text-sm font-medium mb-1">Bounding Box</label>
                        <div className="flex gap-2">
                            <input
                                type="text"
                                value={bboxInput}
                                onChange={(e) => setBboxInput(e.target.value)}
                                placeholder="min_lat,min_lon,max_lat,max_lon"
                                className="flex-1 border rounded px-3 py-2 font-mono text-sm"
                            />
                            <button
                                onClick={handleCreateArea}
                                disabled={loading}
                                className="px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700 disabled:bg-gray-400"
                            >
                                {loading ? "Creating..." : "Create Area"}
                            </button>
                        </div>
                        <p className="text-sm text-gray-500 mt-1">
                            Example: 51.139910,9.405438,51.320090,9.694562 (Germany area)
                        </p>
                    </div>
                </div>
            </div>

            <div className="bg-white border rounded-lg p-4">
                <div className="flex justify-between items-center mb-4">
                    <h3 className="font-semibold">Target Areas ({areas.length})</h3>
                    <div className="flex gap-2">
                        <button
                            onClick={fetchAreas}
                            className="text-sm text-blue-600 hover:underline"
                        >
                            Refresh
                        </button>
                        <button
                            onClick={async () => {
                                if (!confirm("Delete ALL areas, tiles, and batches? This cannot be undone!")) return;
                                try {
                                    // Delete each area
                                    for (const area of areas) {
                                        await axios.delete(`/api/generator/areas/${area.id}`);
                                    }
                                    fetchAreas();
                                    alert("All areas deleted successfully");
                                } catch (error) {
                                    alert("Failed to delete areas: " + error);
                                }
                            }}
                            className="text-sm text-red-600 hover:underline"
                        >
                            Delete All
                        </button>
                    </div>
                </div>

                {areas.length === 0 ? (
                    <p className="text-gray-500 text-center py-8">No areas created yet. Create one above to get started.</p>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full border-collapse">
                            <thead className="bg-gray-50">
                                <tr>
                                    <th className="px-4 py-2 text-left">ID</th>
                                    <th className="px-4 py-2 text-left">Name</th>
                                    <th className="px-4 py-2 text-left">Coordinates</th>
                                    <th className="px-4 py-2 text-left">Status</th>
                                    <th className="px-4 py-2 text-center">Progress</th>
                                    <th className="px-4 py-2 text-center">Leads</th>
                                    <th className="px-4 py-2 text-right">Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                {areas.map((area) => (
                                    <tr key={area.id} className="border-b hover:bg-gray-50">
                                        <td className="px-4 py-3">#{area.id}</td>
                                        <td className="px-4 py-3 font-medium">{area.name}</td>
                                        <td className="px-4 py-3 font-mono text-xs">
                                            {area.min_lat.toFixed(2)},{area.min_lon.toFixed(2)} →<br />
                                            {area.max_lat.toFixed(2)},{area.max_lon.toFixed(2)}
                                        </td>
                                        <td className="px-4 py-3">
                                            <span className={`px-2 py-1 rounded text-xs font-medium ${getStatusColor(area.status)}`}>
                                                {area.status}
                                            </span>
                                        </td>
                                        <td className="px-4 py-3 text-center">
                                            <div className="text-sm">
                                                {area.processed_tiles} / {area.total_tiles}
                                            </div>
                                            <div className="w-full bg-gray-200 rounded-full h-2 mt-1">
                                                <div
                                                    className="bg-blue-600 h-2 rounded-full"
                                                    style={{ width: `${area.total_tiles > 0 ? (area.processed_tiles / area.total_tiles * 100) : 0}%` }}
                                                ></div>
                                            </div>
                                        </td>
                                        <td className="px-4 py-3 text-center font-semibold">{area.total_leads}</td>
                                        <td className="px-4 py-3 text-right">
                                            <div className="flex gap-2 justify-end">
                                                {area.status === "pending" && (
                                                    <button
                                                        onClick={() => handleProcessArea(area.id)}
                                                        disabled={loading}
                                                        className="px-3 py-1 bg-blue-600 text-white rounded hover:bg-blue-700 disabled:bg-gray-400 text-xs"
                                                    >
                                                        Run Area
                                                    </button>
                                                )}
                                                {area.total_leads > 0 && (
                                                    <button
                                                        onClick={() => navigate(`/generator?area=${area.id}`)}
                                                        className="px-3 py-1 bg-purple-600 text-white rounded hover:bg-purple-700 text-xs"
                                                    >
                                                        View Results
                                                    </button>
                                                )}
                                                <button
                                                    onClick={() => handleDeleteArea(area.id)}
                                                    className="px-3 py-1 bg-red-600 text-white rounded hover:bg-red-700 text-xs"
                                                >
                                                    Delete
                                                </button>
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
}
