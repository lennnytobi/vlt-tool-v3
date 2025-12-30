import React, { useEffect, useState } from "react";
import axios from "axios";

interface TileData {
    id: number;
    min_lat: number;
    max_lat: number;
    min_lon: number;
    max_lon: number;
    status: "new" | "scraped" | "in_progress" | "failed";
}

interface TileMapProps {
    onBatchCreated: (batchId: string) => void;
}

const TileMap: React.FC<TileMapProps> = ({ onBatchCreated }) => {
    const [tiles, setTiles] = useState<TileData[]>([]);
    const [loading, setLoading] = useState(false);
    const [bboxInput, setBboxInput] = useState("51.139910,9.405438,51.320090,9.694562");

    useEffect(() => {
        fetchTiles();
    }, []);

    const fetchTiles = async () => {
        try {
            const res = await axios.get("/api/generator/tiles");
            setTiles(res.data);
        } catch (error) {
            console.error("Failed to load tiles", error);
        }
    };

    const handleSeedArea = async () => {
        if (!bboxInput) return;
        try {
            await axios.post("/api/generator/tiles/seed", null, { params: { bbox: bboxInput } });
            fetchTiles();
            alert("Area seeded successfully!");
        } catch (error) {
            alert("Failed to seed area: " + error);
        }
    };

    const handleDelete = async (tileId: number) => {
        if (!confirm("Delete this tile? This will remove it from the grid.")) return;
        try {
            await axios.delete(`/api/generator/tiles/${tileId}`);
            fetchTiles();
        } catch (error) {
            alert("Failed to delete tile: " + error);
        }
    };

    const handleScrape = async (tileId: number) => {
        setLoading(true);
        try {
            const res = await axios.post(`/api/generator/batches?tile_id=${tileId}`);
            onBatchCreated(res.data.id);
            fetchTiles();
        } catch (error: any) {
            alert("Failed to start batch: " + (error.response?.data?.detail || error.message));
        } finally {
            setLoading(false);
        }
    };

    const getStatusColor = (status: string) => {
        switch (status) {
            case "scraped": return "bg-green-100 text-green-800";
            case "in_progress": return "bg-orange-100 text-orange-800";
            case "failed": return "bg-red-100 text-red-800";
            default: return "bg-blue-100 text-blue-800";
        }
    };

    return (
        <div className="p-6 space-y-6">
            <div className="bg-white border rounded-lg p-4">
                <h3 className="font-semibold mb-3">Seed New Area</h3>
                <div className="flex gap-2">
                    <input
                        type="text"
                        value={bboxInput}
                        onChange={(e) => setBboxInput(e.target.value)}
                        placeholder="min_lat,min_lon,max_lat,max_lon"
                        className="flex-1 px-3 py-2 border rounded focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                    <button
                        onClick={handleSeedArea}
                        className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
                    >
                        Seed Area
                    </button>
                </div>
                <p className="text-sm text-gray-500 mt-2">
                    Example: 51.139910,9.405438,51.320090,9.694562 (Germany area)
                </p>
            </div>

            <div className="bg-white border rounded-lg p-4">
                <div className="flex justify-between items-center mb-4">
                    <h3 className="font-semibold">Grid Tiles ({tiles.length})</h3>
                    <div className="flex gap-2">
                        <button
                            onClick={fetchTiles}
                            className="text-sm text-blue-600 hover:underline"
                        >
                            Refresh
                        </button>
                        <button
                            onClick={async () => {
                                if (!confirm(`Delete ALL ${tiles.length} tiles and batches? This cannot be undone!`)) return;
                                try {
                                    await axios.delete("/api/generator/tiles");
                                    fetchTiles();
                                    alert("All tiles deleted successfully");
                                } catch (error) {
                                    alert("Failed to delete tiles: " + error);
                                }
                            }}
                            className="text-sm text-red-600 hover:underline"
                        >
                            Delete All
                        </button>
                    </div>
                </div>

                {tiles.length === 0 ? (
                    <p className="text-gray-500 text-center py-8">
                        No tiles yet. Seed an area to get started.
                    </p>
                ) : (
                    <div className="overflow-x-auto max-h-96 overflow-y-auto">
                        <table className="w-full text-sm">
                            <thead className="bg-gray-50 border-b sticky top-0">
                                <tr>
                                    <th className="px-4 py-2 text-left">ID</th>
                                    <th className="px-4 py-2 text-left">Coordinates</th>
                                    <th className="px-4 py-2 text-left">Status</th>
                                    <th className="px-4 py-2 text-right">Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                {tiles.map((tile) => (
                                    <tr key={tile.id} className="border-b hover:bg-gray-50">
                                        <td className="px-4 py-3">#{tile.id}</td>
                                        <td className="px-4 py-3 font-mono text-xs">
                                            {tile.min_lat.toFixed(4)}, {tile.min_lon.toFixed(4)} →<br />
                                            {tile.max_lat.toFixed(4)}, {tile.max_lon.toFixed(4)}
                                        </td>
                                        <td className="px-4 py-3">
                                            <span className={`px-2 py-1 rounded text-xs font-medium ${getStatusColor(tile.status)}`}>
                                                {tile.status}
                                            </span>
                                        </td>
                                        <td className="px-4 py-3 text-right">
                                            <div className="flex gap-2 justify-end">
                                                {tile.status !== "scraped" && (
                                                    <button
                                                        onClick={() => handleScrape(tile.id)}
                                                        disabled={loading}
                                                        className="px-3 py-1 bg-blue-600 text-white rounded hover:bg-blue-700 disabled:bg-gray-400 text-xs"
                                                    >
                                                        {loading ? "Starting..." : "Scrape"}
                                                    </button>
                                                )}
                                                <button
                                                    onClick={() => handleDelete(tile.id)}
                                                    className="px-3 py-1 bg-red-600 text-white rounded hover:bg-red-700 text-xs"
                                                    title="Delete tile"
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
};

export default TileMap;
