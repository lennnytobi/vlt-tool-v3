import React, { useEffect, useState } from 'react';
import { getLeads, Lead } from '../api';
import LeadTable from '../components/LeadTable';
import { Link } from 'react-router-dom';
import ExportModal from '../components/ExportModal';

const LeadList: React.FC = () => {
    const [leads, setLeads] = useState<Lead[]>([]); // Initialize as empty array
    const [status, setStatus] = useState<string>('all');
    // const [state, setState] = useState<string>('all'); // Removed
    const [sort, setSort] = useState<string>('created_desc');
    const [search, setSearch] = useState<string>('');
    const [page, setPage] = useState<number>(1);
    const [loading, setLoading] = useState(false);

    // Pagination & Stats
    const [totalPages, setTotalPages] = useState(1);
    const [totalLeads, setTotalLeads] = useState(0);

    // Export State
    const [isExportOpen, setIsExportOpen] = useState(false);

    // Debounce Search
    useEffect(() => {
        const timer = setTimeout(() => {
            setPage(1); // Reset to page 1 on search
            fetchLeads();
        }, 500);
        return () => clearTimeout(timer);
    }, [search]);

    // Fetch on filters change
    useEffect(() => {
        fetchLeads();
    }, [page, status, sort]);

    const fetchLeads = async () => {
        setLoading(true);
        try {
            const data = await getLeads({
                page,
                pageSize: 10,  // V5: 10 items
                status: status === 'all' ? undefined : status,
                // state: state === 'all' ? undefined : state, // Removed
                search: search,
                sort: sort
            });

            // V5 Response Structure Handling
            if ('items' in data) {
                setLeads(data.items);
                setTotalPages(data.total_pages);
                setTotalLeads(data.total);
            } else {
                // Fallback safely to empty array if something is wrong
                console.error("Unexpected API response format", data);
                setLeads([]);
            }
        } catch (error) {
            console.error("Failed to fetch leads", error);
            setLeads([]);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="container mx-auto px-4 py-8">
            <div className="flex justify-between items-center mb-8">
                <h1 className="text-3xl font-bold text-gray-800">Lead List</h1>

                <div className="flex gap-4">
                    {/* Export Button */}
                    <button
                        onClick={() => setIsExportOpen(true)}
                        className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700 shadow-sm"
                    >
                        <span>📥</span> Export
                    </button>

                    {/* Pagination Controls (Top) */}
                    <div className="flex items-center gap-2 bg-white p-2 rounded shadow-sm border">
                        <button
                            onClick={() => setPage(p => Math.max(1, p - 1))}
                            disabled={page === 1}
                            className="px-3 py-1 rounded hover:bg-gray-100 disabled:opacity-50 text-gray-700"
                        >
                            ◀
                        </button>
                        <span className="text-sm text-gray-600">Page</span>
                        <input
                            type="number"
                            min={1}
                            max={totalPages}
                            value={page}
                            onChange={(e) => {
                                const val = parseInt(e.target.value);
                                if (!isNaN(val) && val >= 1 && val <= totalPages) setPage(val);
                            }}
                            className="w-12 text-center border rounded p-1 text-sm bg-gray-50"
                        />
                        <span className="text-sm text-gray-600">of {totalPages} ({totalLeads} total)</span>
                        <button
                            onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                            disabled={page === totalPages}
                            className="px-3 py-1 rounded hover:bg-gray-100 disabled:opacity-50 text-gray-700"
                        >
                            ▶
                        </button>
                    </div>
                </div>
            </div>

            <ExportModal
                isOpen={isExportOpen}
                onClose={() => setIsExportOpen(false)}
                currentFilters={{
                    status: status === 'all' ? undefined : status,
                    // state: state === 'all' ? undefined : state, // Removed
                    search
                }}
            />

            <div className="mb-6 flex flex-wrap gap-4 items-center justify-between bg-white p-4 rounded shadow-sm">
                <div className="flex gap-4 flex-wrap">
                    <select
                        value={status}
                        onChange={(e) => { setStatus(e.target.value); setPage(1); }}
                        className="bg-gray-50 border border-gray-300 text-gray-900 text-sm rounded-lg focus:ring-blue-500 focus:border-blue-500 block p-2.5"
                    >
                        <option value="all">All Status</option>
                        <option value="offen">Offen</option>
                        <option value="fertig">Fertig</option>
                    </select>

                    {/* State Filter Removed */}

                    <select
                        value={sort}
                        onChange={(e) => { setSort(e.target.value); setPage(1); }}
                        className="bg-gray-50 border border-gray-300 text-gray-900 text-sm rounded-lg focus:ring-blue-500 focus:border-blue-500 block p-2.5"
                    >
                        <option value="created_desc">Newest First</option>
                        <option value="score_desc">Highest Score</option>
                    </select>
                </div>

                <div className="relative">
                    <input
                        type="text"
                        placeholder="Search name..."
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        className="bg-gray-50 border border-gray-300 text-gray-900 text-sm rounded-lg focus:ring-blue-500 focus:border-blue-500 block w-full p-2.5"
                    />
                </div>
            </div>

            {loading ? (
                <div className="text-center py-10 text-gray-500">Loading leads...</div>
            ) : (
                <LeadTable leads={leads} />
            )}
        </div>
    );
};

export default LeadList;
