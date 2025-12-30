import React, { useState } from 'react';
import { exportLeads } from '../api';

interface ExportModalProps {
    isOpen: boolean;
    onClose: () => void;
    currentFilters: {
        status: string;
        state: string;
        search: string;
    }
}

const AVAILABLE_COLUMNS = [
    { key: 'name', label: 'Name' },
    { key: 'address', label: 'Address' },
    { key: 'state', label: 'State' },
    { key: 'phone', label: 'Phone' },
    { key: 'website', label: 'Website' },
    { key: 'industry', label: 'Industry' },
    { key: 'lat', label: 'Latitude' },
    { key: 'lon', label: 'Longitude' },
    { key: 'status', label: 'Status' },
    { key: 'score', label: 'Score' },
    { key: 'lead_types', label: 'Lead Types' },
    { key: 'roof_size_m2', label: 'Roof Size (m²)' },
    { key: 'roof_size_approved', label: 'Roof Approved' },
    { key: 'storage_potential', label: 'Storage Potential' },
    { key: 'substation_proximity', label: 'Substation Prox.' },
    { key: 'solar_potential_kwh_per_kwp', label: 'Solar Potential' },
    { key: 'pv_existing', label: 'PV Existing' },
    { key: 'notes', label: 'Notes' },
    { key: 'created_at', label: 'Created At' },
];

const ExportModal: React.FC<ExportModalProps> = ({ isOpen, onClose, currentFilters }) => {
    const [format, setFormat] = useState<'xlsx' | 'csv'>('xlsx');
    const [selectedColumns, setSelectedColumns] = useState<string[]>([]); // Empty = All

    if (!isOpen) return null;

    const handleDownload = async () => {
        try {
            await exportLeads({
                ...currentFilters,
                format,
                columns: selectedColumns
            });
            onClose();
        } catch (error) {
            alert("Export failed. Please try again.");
            console.error(error);
        }
    };

    const toggleColumn = (key: string) => {
        if (selectedColumns.length === 0) {
            // First click switches from "All" (implied empty) to "All except this one" logic?
            // Actually, let's say Empty = All.
            // If user clicks one, it means they want valid selection.
            // Better UX: Initialize with ALL selected if logic is complex, or Empty = All.
            // Let's stick to: Empty = All. If they click one, we start building specific list?
            // Issue: Hard to "deselect one" from All if All is empty.
            // Revised UX: Initialize with ALL keys.
            const allKeys = AVAILABLE_COLUMNS.map(c => c.key);
            // If currently empty (all), initialize with all minus the one clicked (wait, logic flip)
            // Simple: Just pre-fill state with all keys on mount?
            // Simplest: Button "Select All" / "Deselect All".
            // Let's just create a local state initialized with ALL keys.
            const newSet = allKeys.filter(k => k !== key);
            setSelectedColumns(newSet);
        } else {
            if (selectedColumns.includes(key)) {
                setSelectedColumns(selectedColumns.filter(c => c !== key));
            } else {
                setSelectedColumns([...selectedColumns, key]);
            }
        }
    };

    // Initialize columns on first open (trickier in functional component without effect)
    // We'll treat "Empty Array" as "Select All" only for API.
    // But for UI, checkboxes need to be checked.
    // Visual logic: `isChecked = selectedColumns.length === 0 || selectedColumns.includes(key)`
    // Interaction: If length is 0 and I click one to uncheck it, I need to fill the array with all OTHERS.

    const isChecked = (key: string) => selectedColumns.length === 0 || selectedColumns.includes(key);

    const handleToggle = (key: string) => {
        if (selectedColumns.length === 0) {
            // currently "All". User wants to uncheck this one.
            // So we select ALL except this one.
            const allKeys = AVAILABLE_COLUMNS.map(c => c.key);
            setSelectedColumns(allKeys.filter(k => k !== key));
        } else {
            if (selectedColumns.includes(key)) {
                setSelectedColumns(selectedColumns.filter(c => c !== key));
            } else {
                setSelectedColumns([...selectedColumns, key]);
            }
        }
    };

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
            <div className="bg-white rounded-lg p-6 w-[600px] max-h-[90vh] overflow-y-auto">
                <h2 className="text-2xl font-bold mb-4">Export Leads</h2>

                <div className="mb-6">
                    <label className="block mb-2 font-medium">Format</label>
                    <div className="flex gap-4">
                        <label className="flex items-center gap-2 cursor-pointer">
                            <input
                                type="radio"
                                name="format"
                                value="xlsx"
                                checked={format === 'xlsx'}
                                onChange={() => setFormat('xlsx')}
                            />
                            <span>Excel (.xlsx)</span>
                        </label>
                        <label className="flex items-center gap-2 cursor-pointer">
                            <input
                                type="radio"
                                name="format"
                                value="csv"
                                checked={format === 'csv'}
                                onChange={() => setFormat('csv')}
                            />
                            <span>CSV (.csv)</span>
                        </label>
                    </div>
                </div>

                <div className="mb-6">
                    <div className="flex justify-between items-center mb-2">
                        <label className="font-medium">Columns</label>
                        <div className="text-sm space-x-2">
                            <button
                                onClick={() => setSelectedColumns([])}
                                className="text-blue-600 hover:underline"
                            >
                                Select All
                            </button>
                            <button
                                onClick={() => setSelectedColumns(['name'])} // Minimal
                                className="text-blue-600 hover:underline"
                            >
                                Clear
                            </button>
                        </div>
                    </div>

                    <div className="grid grid-cols-2 gap-2 max-h-60 overflow-y-auto border p-2 rounded">
                        {AVAILABLE_COLUMNS.map(col => (
                            <label key={col.key} className="flex items-center gap-2 text-sm cursor-pointer hover:bg-gray-50 p-1 rounded">
                                <input
                                    type="checkbox"
                                    checked={isChecked(col.key)}
                                    onChange={() => handleToggle(col.key)}
                                />
                                {col.label}
                            </label>
                        ))}
                    </div>
                </div>

                <div className="flex justify-end gap-3 mt-4 pt-4 border-t">
                    <button
                        onClick={onClose}
                        className="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded"
                    >
                        Cancel
                    </button>
                    <button
                        onClick={handleDownload}
                        className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
                    >
                        Download Export
                    </button>
                </div>
            </div>
        </div>
    );
};

export default ExportModal;
