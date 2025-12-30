import React, { useState, useEffect } from 'react';
import { getImportBatches, deleteImportBatch, ImportBatch } from '../api';
import ImportWizard from '../components/ImportWizard';

const LeadGenerator = () => {
    // Tab state removed
    // State for ImportWizard handled internally or via Api
    const [batches, setBatches] = useState<ImportBatch[]>([]);

    const fetchBatches = async () => {
        try {
            const data = await getImportBatches();
            setBatches(data);
        } catch (err) {
            console.error("Failed to fetch batches", err);
        }
    };

    useEffect(() => {
        fetchBatches();
    }, []);

    const handleDeleteBatch = async (id: number) => {
        if (!window.confirm("Sind Sie sicher? Dies wird alle Leads aus diesem Import löschen.")) return;
        try {
            await deleteImportBatch(id);
            fetchBatches();
        } catch (err) {
            alert("Fehler beim Löschen");
        }
    };

    return (
        <div className="space-y-6">
            <h1 className="text-3xl font-bold text-gray-900">Lead Generator</h1>

            <div className="bg-white shadow rounded-lg overflow-hidden">
                <div className="p-6">
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                        {/* Left: Smart Import Wizard */}
                        <div>
                            <ImportWizard onSuccess={fetchBatches} />
                        </div>

                        {/* Right: History */}
                        <div>
                            <h2 className="text-xl font-semibold mb-4">Import History</h2>
                            {batches.length === 0 ? (
                                <p className="text-gray-500 text-sm">No imports yet.</p>
                            ) : (
                                <div className="border rounded overflow-hidden">
                                    <table className="min-w-full divide-y divide-gray-200">
                                        <thead className="bg-gray-50">
                                            <tr>
                                                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">File</th>
                                                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Date</th>
                                                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Leads</th>
                                                <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">Action</th>
                                            </tr>
                                        </thead>
                                        <tbody className="bg-white divide-y divide-gray-200">
                                            {batches.map((batch) => (
                                                <tr key={batch.id}>
                                                    <td className="px-4 py-3 text-sm text-gray-900 truncate max-w-[150px]" title={batch.filename}>{batch.filename}</td>
                                                    <td className="px-4 py-3 text-sm text-gray-500">
                                                        {new Date(batch.imported_at).toLocaleDateString()}
                                                    </td>
                                                    <td className="px-4 py-3 text-sm text-gray-900 font-medium">{batch.lead_count}</td>
                                                    <td className="px-4 py-3 text-right text-sm">
                                                        <button
                                                            onClick={() => handleDeleteBatch(batch.id)}
                                                            className="text-red-600 hover:text-red-900"
                                                            title="Delete Batch"
                                                        >
                                                            🗑️
                                                        </button>
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default LeadGenerator;
