
import React, { useState } from "react";
import AreaManager from "./AreaManager";
import BatchPreview from "./BatchPreview";

const AutoGenerator: React.FC = () => {
    const [activeTab, setActiveTab] = useState<"areas" | "preview">("areas");
    const [activeBatchId, setActiveBatchId] = useState<string | null>(null);

    const handleBatchCreated = (batchId: string) => {
        setActiveBatchId(batchId);
        setActiveTab("preview");
    };

    return (
        <div className="flex flex-col h-[600px] border rounded-lg bg-white shadow">
            {/* Sub-header */}
            <div className="flex items-center justify-between p-4 border-b">
                <h2 className="text-lg font-semibold">Area-Based Lead Generator</h2>
                <div className="flex gap-2">
                    <button
                        onClick={() => setActiveTab("areas")}
                        className={`px-3 py-1 rounded text-sm ${activeTab === "areas" ? "bg-blue-100 text-blue-700" : "bg-gray-100 text-gray-600"}`}
                    >
                        Area Manager
                    </button>
                    <button
                        onClick={() => setActiveTab("preview")}
                        className={`px-3 py-1 rounded text-sm ${activeTab === "preview" ? "bg-blue-100 text-blue-700" : "bg-gray-100 text-gray-600"}`}
                        disabled={!activeBatchId}
                    >
                        Batch Preview
                    </button>
                </div>
            </div>

            <div className="flex-1 overflow-auto relative p-4">
                {activeTab === "areas" && <AreaManager />}
                {activeTab === "preview" && activeBatchId && (
                    <BatchPreview batchId={activeBatchId} onBack={() => setActiveTab("areas")} />
                )}
                {activeTab === "preview" && !activeBatchId && (
                    <div className="flex h-full items-center justify-center text-gray-400">
                        No batch active. Create and run an area first.
                    </div>
                )}
            </div>
        </div>
    );
};

export default AutoGenerator;
