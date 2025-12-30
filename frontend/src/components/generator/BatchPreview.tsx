
import React, { useEffect, useState } from "react";
import axios from "axios";
import { BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";

interface BatchPreviewProps {
    batchId: string;
    onBack: () => void;
}

interface BatchLead {
    id: number;
    name: string;
    address: string;
    roof_size_m2: number;
    score: number;
}

interface BatchStats {
    total_candidates: number;
    roof_distribution: Record<string, number>;
}

interface FieldAnalytics {
    filled: number;
    empty: number;
    percentage: number;
}

interface Analytics {
    total: number;
    fields: Record<string, FieldAnalytics>;
}

const BatchPreview: React.FC<BatchPreviewProps> = ({ batchId, onBack }) => {
    const [status, setStatus] = useState("queued");
    const [leads, setLeads] = useState<BatchLead[]>([]);
    const [analytics, setAnalytics] = useState<Analytics | null>(null);
    const [stats, setStats] = useState<BatchStats | null>(null);

    useEffect(() => {
        let interval: number | null = null;

        const checkStatus = async () => {
            try {
                const res = await axios.get(`/api/generator/batches/${batchId}`);
                const newStatus = res.data.status;
                setStatus(newStatus);

                // Stop polling on terminal states
                if (['ready', 'imported', 'failed', 'cleared'].includes(newStatus)) {
                    if (interval) {
                        clearInterval(interval);
                        interval = null;
                    }
                }

                if (newStatus === "ready" || newStatus === "imported") {
                    fetchDetails();
                }
            } catch (err) {
                console.error(err);
            }
        };

        checkStatus();
        interval = setInterval(checkStatus, 2000);

        return () => {
            if (interval) clearInterval(interval);
        };
    }, [batchId]);

    const fetchDetails = async () => {
        const [l, s, a] = await Promise.all([
            axios.get(`/api/generator/batches/${batchId}/leads`),
            axios.get(`/api/generator/batches/${batchId}/stats`),
            axios.get(`/api/generator/batches/${batchId}/analytics`)
        ]);
        setLeads(l.data);
        setStats(s.data);
        setAnalytics(a.data);
    };

    const handleImport = async () => {
        if (!confirm("Confirm import?")) return;
        try {
            await axios.post(`/api/generator/batches/${batchId}/import`);
            alert("Imported successfully!");
            onBack();
        } catch (err) {
            alert("Import failed");
        }
    };

    const handleDiscard = async () => {
        if (!confirm("Discard batch??")) return;
        try {
            await axios.post(`/api/generator/batches/${batchId}/discard`);
            onBack();
        } catch (err) {
            alert("Discard failed");
        }
    };

    const chartData = stats ? Object.entries(stats.roof_distribution).map(([range, count]) => ({ range, count })) : [];

    return (
        <div className="p-6 overflow-auto h-full space-y-6">
            <div>
                <button onClick={onBack} className="text-blue-600 hover:underline mb-4">← Back</button>
                <h2 className="text-2xl font-bold">Batch Preview ({status})</h2>
            </div>

            {/* Data Quality Analytics */}
            {analytics && (
                <div className="bg-white border rounded-lg p-4">
                    <h3 className="font-semibold mb-3">Data Quality Analytics ({analytics.total} leads)</h3>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                        {Object.entries(analytics.fields).map(([field, data]) => (
                            <div key={field} className="border rounded p-3">
                                <div className="text-sm font-medium text-gray-700 capitalize mb-1">
                                    {field.replace(/_/g, ' ')}
                                </div>
                                <div className="text-2xl font-bold text-blue-600">
                                    {data.percentage}%
                                </div>
                                <div className="text-xs text-gray-500">
                                    {data.filled} filled, {data.empty} empty
                                </div>
                                <div className="mt-2 w-full bg-gray-200 rounded-full h-2">
                                    <div
                                        className="bg-blue-600 h-2 rounded-full"
                                        style={{ width: `${data.percentage}%` }}
                                    />
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {status === "scraping" && (
                <div className="bg-blue-50 p-4 rounded text-blue-700 animate-pulse">
                    Scraping in progress... please wait.
                </div>
            )}

            {status === "failed" && (
                <div className="bg-red-50 p-4 rounded text-red-700">
                    Scraping failed. Please discard and try again.
                    <button onClick={handleDiscard} className="ml-4 underline">Discard</button>
                </div>
            )}

            {stats && (
                <div className="grid grid-cols-2 gap-4">
                    <div className="bg-gray-50 p-4 rounded">
                        <h3 className="font-semibold text-lg mb-2">Details</h3>
                        <p className="text-3xl font-bold text-blue-600">{stats.total_candidates}</p>
                        <p className="text-gray-500">Candidates Found</p>
                    </div>
                    <div className="bg-gray-50 p-4 rounded h-64 flex flex-col">
                        <h3 className="font-semibold mb-2">Roof Sizes</h3>
                        <div className="flex-1">
                            <BarChart width={300} height={200} data={chartData}>
                                <CartesianGrid strokeDasharray="3 3" />
                                <XAxis dataKey="range" fontSize={12} />
                                <YAxis />
                                <Tooltip />
                                <Bar dataKey="count" fill="#3b82f6" />
                            </BarChart>
                        </div>
                    </div>
                </div>
            )}

            {leads.length > 0 && (
                <div>
                    <div className="flex justify-between items-center mb-4">
                        <h3 className="font-bold">Candidates Preview</h3>
                        <div className="space-x-2">
                            <button onClick={handleDiscard} className="px-3 py-1 border border-red-500 text-red-500 rounded hover:bg-red-50">
                                Discard
                            </button>
                            <button onClick={handleImport} className="px-3 py-1 bg-green-600 text-white rounded hover:bg-green-700">
                                Import All
                            </button>
                        </div>
                    </div>
                    <table className="w-full text-sm text-left border rounded">
                        <thead className="bg-gray-100">
                            <tr>
                                <th className="p-2 border-b">Name</th>
                                <th className="p-2 border-b">Address</th>
                                <th className="p-2 border-b">Roof Area (m²)</th>
                                <th className="p-2 border-b">Score</th>
                            </tr>
                        </thead>
                        <tbody>
                            {leads.slice(0, 50).map(l => (
                                <tr key={l.id} className="border-b hover:bg-gray-50">
                                    <td className="p-2">{l.name || "Unknown"}</td>
                                    <td className="p-2">{l.address}</td>
                                    <td className="p-2">{l.roof_size_m2}</td>
                                    <td className="p-2">{l.score}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                    <p className="text-center text-xs text-gray-500 mt-2">Showing first 50 candidates.</p>
                </div>
            )}
        </div>
    );
};

export default BatchPreview;
