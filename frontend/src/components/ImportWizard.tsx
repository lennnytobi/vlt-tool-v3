import React, { useState } from 'react';
import { previewImport, processImport } from '../api';
import clsx from 'clsx';
import { CheckCircleIcon, ExclamationCircleIcon, ArrowRightIcon, CloudArrowUpIcon } from '@heroicons/react/24/outline';

// Available System Fields
const SYSTEM_FIELDS = [
    { key: 'name', label: 'Name (Required)', required: true },
    { key: 'lat', label: 'Latitude (Required)', required: true },
    { key: 'lon', label: 'Longitude (Required)', required: true },
    { key: 'id', label: 'External ID (Optional)', required: false },
    { key: 'score', label: 'Score (Initial)', required: false },
    { key: 'lead_types', label: 'Lead Types (Comma sep)', required: false },
    { key: 'industry', label: 'Industry', required: false },
    { key: 'phone', label: 'Phone', required: false },
    { key: 'website', label: 'Website', required: false },
    { key: 'address', label: 'Address', required: false },
    { key: 'notes', label: 'Notes (Appends)', required: false },
    { key: 'roof_size_m2', label: 'Roof Size (m²)', required: false },
];

interface Props {
    onSuccess: () => void;
}

const ImportWizard: React.FC<Props> = ({ onSuccess }) => {
    const [step, setStep] = useState<1 | 2 | 3>(1);
    const [file, setFile] = useState<File | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    // Preview Data
    const [headers, setHeaders] = useState<string[]>([]);
    const [previewRows, setPreviewRows] = useState<any[]>([]);
    const [totalRows, setTotalRows] = useState(0);

    // Mapping State: { "CSV Header": "system_field" }
    const [mapping, setMapping] = useState<Record<string, string>>({});

    // Step 1: Upload & Preview
    const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0]);
            setError(null);
            setLoading(true);
            try {
                const data = await previewImport(e.target.files[0]);
                setHeaders(data.headers);
                setPreviewRows(data.preview_rows);
                setTotalRows(data.total_rows);

                // Auto-Map
                const autoMap: Record<string, string> = {};
                data.headers.forEach(h => {
                    const norm = h.toLowerCase();
                    // Simple heuristic
                    if (norm.includes('name') || norm.includes('firma')) autoMap[h] = 'name';
                    else if (norm.includes('lat') || norm.includes('breite')) autoMap[h] = 'lat';
                    else if (norm.includes('lon') || norm.includes('länge')) autoMap[h] = 'lon';
                    else if (norm.includes('addres') || norm.includes('straße')) autoMap[h] = 'address';
                    else if (norm.includes('tel') || norm.includes('phone')) autoMap[h] = 'phone';
                    else if (norm.includes('web')) autoMap[h] = 'website';
                    else if (norm.includes('industry') || norm.includes('branche')) autoMap[h] = 'industry';
                });
                setMapping(autoMap);
                setStep(2);
            } catch (err: any) {
                setError(err.response?.data?.detail || "Failed to parse file");
            } finally {
                setLoading(false);
            }
        }
    };

    // Step 2: Mapping Logic
    const handleMapChange = (header: string, field: string) => {
        setMapping(prev => ({ ...prev, [header]: field }));
    };

    const validateMapping = () => {
        const mappedFields = Object.values(mapping);
        const missing = SYSTEM_FIELDS.filter(f => f.required && !mappedFields.includes(f.key));
        if (missing.length > 0) {
            setError(`Missing required fields: ${missing.map(f => f.label).join(', ')}`);
            return false;
        }
        return true;
    };

    const handleProcess = async () => {
        if (!validateMapping()) return;
        if (!file) return;

        setLoading(true);
        setError(null);
        try {
            await processImport(file, mapping);
            setStep(3);
            onSuccess();
        } catch (err: any) {
            setError(err.response?.data?.detail || "Import failed");
        } finally {
            setLoading(false);
        }
    };

    // Render
    return (
        <div className="bg-white p-6 rounded-lg shadow-sm border border-gray-200">
            {/* Steps Indicator */}
            <div className="flex items-center justify-between mb-8 text-sm">
                <div className={clsx("flex items-center", step >= 1 ? "text-blue-600 font-semibold" : "text-gray-400")}>
                    <span className="w-6 h-6 rounded-full border border-current flex items-center justify-center mr-2">1</span>
                    Upload
                </div>
                <div className="flex-1 h-px bg-gray-200 mx-4" />
                <div className={clsx("flex items-center", step >= 2 ? "text-blue-600 font-semibold" : "text-gray-400")}>
                    <span className="w-6 h-6 rounded-full border border-current flex items-center justify-center mr-2">2</span>
                    Map Columns
                </div>
                <div className="flex-1 h-px bg-gray-200 mx-4" />
                <div className={clsx("flex items-center", step >= 3 ? "text-blue-600 font-semibold" : "text-gray-400")}>
                    <span className="w-6 h-6 rounded-full border border-current flex items-center justify-center mr-2">3</span>
                    Done
                </div>
            </div>

            {error && (
                <div className="mb-6 p-4 bg-red-50 text-red-700 rounded-md flex items-center">
                    <ExclamationCircleIcon className="w-5 h-5 mr-2" />
                    {error}
                </div>
            )}

            {step === 1 && (
                <div className="text-center py-10 border-2 border-dashed border-gray-300 rounded-lg bg-gray-50 hover:bg-gray-100 transition-colors">
                    <CloudArrowUpIcon className="w-12 h-12 text-gray-400 mx-auto mb-4" />
                    <h3 className="text-lg font-medium text-gray-900 mb-2">Upload CSV or Excel</h3>
                    <p className="text-sm text-gray-500 mb-6">Drag and drop or click to select</p>
                    <input
                        type="file"
                        id="file-upload"
                        className="hidden"
                        accept=".csv, .xlsx, .xls"
                        onChange={handleFileSelect}
                        disabled={loading}
                    />
                    <label
                        htmlFor="file-upload"
                        className="inline-flex items-center px-4 py-2 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 cursor-pointer"
                    >
                        {loading ? "Analyzing..." : "Select File"}
                    </label>
                </div>
            )}

            {step === 2 && (
                <div>
                    <h3 className="text-md font-semibold mb-4">Map Your Columns</h3>
                    <div className="overflow-x-auto border rounded-lg">
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead className="bg-gray-50">
                                <tr>
                                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Your Header</th>
                                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Preview Value</th>
                                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Map To Field</th>
                                </tr>
                            </thead>
                            <tbody className="bg-white divide-y divide-gray-200">
                                {headers.map((header) => {
                                    const sample = previewRows[0] ? previewRows[0][header] : '-';
                                    return (
                                        <tr key={header}>
                                            <td className="px-4 py-2 text-sm font-medium text-gray-900">{header}</td>
                                            <td className="px-4 py-2 text-sm text-gray-500 truncate max-w-[200px]">{String(sample)}</td>
                                            <td className="px-4 py-2">
                                                <select
                                                    className="block w-full text-sm border-gray-300 rounded-md focus:ring-blue-500 focus:border-blue-500"
                                                    value={mapping[header] || ''}
                                                    onChange={(e) => handleMapChange(header, e.target.value)}
                                                >
                                                    <option value="">-- Ignore --</option>
                                                    {SYSTEM_FIELDS.map(f => (
                                                        <option key={f.key} value={f.key}>
                                                            {f.label}
                                                        </option>
                                                    ))}
                                                </select>
                                            </td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>
                    </div>

                    <div className="mt-6 flex justify-end">
                        <button
                            onClick={handleProcess}
                            disabled={loading}
                            className={clsx(
                                "inline-flex items-center px-6 py-2 border border-transparent rounded-md shadow-sm text-sm font-medium text-white",
                                loading ? "bg-gray-400" : "bg-green-600 hover:bg-green-700"
                            )}
                        >
                            {loading ? "Importing..." : "Start Import"}
                            <ArrowRightIcon className="ml-2 w-4 h-4" />
                        </button>
                    </div>
                </div>
            )}

            {step === 3 && (
                <div className="text-center py-10">
                    <div className="mx-auto flex items-center justify-center h-12 w-12 rounded-full bg-green-100 mb-4">
                        <CheckCircleIcon className="h-6 w-6 text-green-600" />
                    </div>
                    <h3 className="text-lg font-medium text-gray-900">Import Successful!</h3>
                    <p className="text-sm text-gray-500 mt-2">Your leads have been added to the database.</p>
                    <button
                        onClick={() => { setStep(1); setFile(null); setHeaders([]); setMapping({}); }}
                        className="mt-6 text-blue-600 hover:text-blue-800 font-medium text-sm"
                    >
                        Import Another File
                    </button>
                </div>
            )}
        </div>
    );
};

export default ImportWizard;
