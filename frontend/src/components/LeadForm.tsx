import React, { useState, useEffect } from 'react';
import { Lead } from '../api';
import { buildExternalLinks, normalizeCoord } from '../lib/externalLinks';
import clsx from 'clsx';

interface LeadFormProps {
    lead: Lead;
    onSave: (data: Partial<Lead>, shouldCompile?: boolean) => Promise<void>;
    onDownloadVCard?: () => void;
    // Navigation
    onNext?: () => void;
    onPrev?: () => void;
    hasNext?: boolean;
    hasPrev?: boolean;
}

const ScoreBadge: React.FC<{ score: number }> = ({ score }) => {
    let colorClass = "";
    if (score >= 80) colorClass = "text-green-500";
    else if (score >= 50) colorClass = "text-yellow-500";
    else if (score > 0) colorClass = "text-red-500";
    else colorClass = "text-gray-200";

    const circumference = 2 * Math.PI * 30; // Larger radius
    const offset = circumference - (score / 100) * circumference;

    return (
        <div className="flex flex-col items-center">
            <div className="relative w-24 h-24"> {/* Enlarged */}
                <svg className="w-full h-full transform -rotate-90">
                    <circle cx="48" cy="48" r="30" stroke="currentColor" strokeWidth="6" fill="transparent" className="text-gray-200" />
                    <circle cx="48" cy="48" r="30" stroke="currentColor" strokeWidth="6" fill="transparent" strokeDasharray={circumference} strokeDashoffset={offset} className={colorClass} />
                </svg>
                <div className="absolute top-0 left-0 w-full h-full flex items-center justify-center">
                    <span className="text-3xl font-bold text-gray-700">{score}</span>
                </div>
            </div>
            <span className="text-sm font-bold text-gray-500 uppercase tracking-wide mt-1">Score</span>
        </div>
    );
};

const LinkButton: React.FC<{ href: string; label: string; color: string }> = ({ href, label, color }) => {
    const colorClasses: Record<string, string> = {
        blue: "bg-blue-50 text-blue-700 hover:bg-blue-100 border-blue-200",
        green: "bg-green-50 text-green-700 hover:bg-green-100 border-green-200",
        indigo: "bg-indigo-50 text-indigo-700 hover:bg-indigo-100 border-indigo-200",
        yellow: "bg-yellow-50 text-yellow-700 hover:bg-yellow-100 border-yellow-200",
        orange: "bg-orange-50 text-orange-700 hover:bg-orange-100 border-orange-200",
        gray: "bg-gray-100 text-gray-700 hover:bg-gray-200 border-gray-300",
    };
    return (
        <a href={href} target="_blank" rel="noreferrer" className={clsx("px-3 py-1.5 rounded text-sm font-medium border transition-colors inline-block", colorClasses[color] || colorClasses['gray'])}>
            {label} ↗
        </a>
    );
};

const LeadForm: React.FC<LeadFormProps> = ({ lead, onSave, onNext, onPrev, hasNext, hasPrev }) => {
    const [formData, setFormData] = useState<Partial<Lead>>({});

    useEffect(() => {
        setFormData({
            substation_proximity: lead.substation_proximity,
            solar_potential_kwh_per_kwp: lead.solar_potential_kwh_per_kwp,
            roof_size_m2: lead.roof_size_m2,
            roof_size_approved: lead.roof_size_approved,
            website: lead.website,
            phone: lead.phone,
            industry: lead.industry,
            pv_existing: lead.pv_existing,
            notes: lead.notes || "",
            lead_types: lead.lead_types || ['pv_dach'], // Default list
            storage_potential: lead.storage_potential || false,
        });
    }, [lead]);

    const [submitting, setSubmitting] = useState(false);
    const [copySuccess, setCopySuccess] = useState(false);
    const links = buildExternalLinks(lead);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        saveAndAction(true);
    };

    const saveAndAction = async (compile: boolean = false, navAction?: () => void) => {
        setSubmitting(true);
        try {
            await onSave(formData, compile);
            if (navAction) navAction();
        } catch (err) {
            console.error(err);
        } finally {
            setSubmitting(false);
        }
    };

    const updateField = (field: keyof Lead, value: any) => {
        setFormData(prev => ({ ...prev, [field]: value }));
    };

    const toggleLeadType = (type: string) => {
        const current = formData.lead_types || [];
        if (current.includes(type)) {
            updateField('lead_types', current.filter(t => t !== type));
        } else {
            updateField('lead_types', [...current, type]);
        }
    };

    const handleCopyCoords = () => {
        const text = `${lead.lat},${lead.lon}`;
        navigator.clipboard.writeText(text).then(() => {
            setCopySuccess(true);
            setTimeout(() => setCopySuccess(false), 2000);
        });
    };

    return (
        <div className="flex flex-col h-full relative">
            <div className="space-y-6 pb-6">
                {/* Header */}
                <div className="bg-white shadow rounded-lg p-6">
                    <div className="flex justify-between items-start">
                        <div>
                            <h1 className="text-2xl font-bold text-gray-900">{lead.name}</h1>
                            <p className="text-gray-600 mt-1">{lead.address}</p>
                            <div className="mt-2 text-sm text-gray-500 flex items-center gap-2">
                                <span>{normalizeCoord(lead.lat)}, {normalizeCoord(lead.lon)}</span>
                                <button onClick={handleCopyCoords} className="text-blue-600 hover:text-blue-800 text-xs border border-blue-200 rounded px-1.5 py-0.5">
                                    {copySuccess ? "Kopiert!" : "Kopieren"}
                                </button>
                                <span className="mx-1">•</span>
                                <span>{lead.state || 'Unbekanntes BL'}</span>
                            </div>
                            <div className="mt-3">
                                <span className={clsx("px-3 py-1 rounded-full text-xs font-bold uppercase", lead.status === 'fertig' ? "bg-green-100 text-green-800" : "bg-yellow-100 text-yellow-800")}>
                                    {lead.status === 'fertig' ? "Fertig" : "Offen"}
                                </span>
                            </div>
                        </div>
                        <div className="flex flex-col items-center gap-2">
                            <ScoreBadge score={lead.score} />
                        </div>
                    </div>

                    <div className="mt-6 border-t pt-4">
                        <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Links & Ressourcen</h4>
                        <div className="flex flex-wrap gap-2">
                            <LinkButton href={links.googleMapsUrl} label="Google Maps" color="blue" />
                            <LinkButton href={links.osmUrl} label="OpenStreetMap" color="green" />
                            <LinkButton href={links.flosmPowergridUrl} label="FLOSM (Netz)" color="indigo" />
                            <LinkButton href={links.mastrUrl} label="MaStR" color="yellow" />
                            <LinkButton href={links.eoSolarUrl} label="EO Solar" color="orange" />
                            <LinkButton href={links.websiteSearchUrl} label="Web Suche" color="gray" />
                        </div>
                    </div>
                </div>

                <form id="lead-form" onSubmit={handleSubmit} className="space-y-6">

                    {/* 0. Klassifizierung */}
                    <div className="bg-white shadow rounded-lg p-6">
                        <div className="flex justify-between items-start mb-4 border-b pb-2">
                            <h3 className="text-lg font-semibold">Klassifizierung</h3>
                            <LinkButton href={links.googleMapsUrl} label="Google Maps Öffnen" color="blue" />
                        </div>
                        <div className="grid grid-cols-1 gap-6">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-2">Lead Typen (Mehrfachauswahl möglich)</label>
                                <div className="flex gap-2 flex-wrap">
                                    {['pv_dach', 'storage', 'pv_space', 'unknown'].map((type) => {
                                        const isSelected = formData.lead_types?.includes(type);
                                        return (
                                            <button
                                                key={type}
                                                type="button"
                                                onClick={() => toggleLeadType(type)}
                                                className={clsx(
                                                    "px-4 py-2 rounded-lg border font-medium transition-all capitalize",
                                                    isSelected
                                                        ? "bg-blue-600 text-white border-blue-600 shadow-sm"
                                                        : "bg-white text-gray-600 border-gray-300 hover:bg-gray-50"
                                                )}
                                            >
                                                {type === 'pv_space' ? 'Freifläche' : type.replace('_', ' ')}
                                                {isSelected && ' ✓'}
                                            </button>
                                        );
                                    })}
                                </div>
                                {/* Info Text for Storage logic */}
                                {formData.lead_types?.includes('storage') && (
                                    <p className="text-xs text-blue-600 mt-2 bg-blue-50 p-2 rounded inline-block">
                                        ℹ️ "Storage" gewählt: Prüfen Sie ob Platz (12x12m) vorhanden ist.
                                    </p>
                                )}
                            </div>
                        </div>
                    </div>

                    {/* 1. Umspannwerk */}
                    <div className="bg-white shadow rounded-lg p-6 relative">
                        <div className="flex justify-between items-start mb-4 border-b pb-2">
                            <h3 className="text-lg font-semibold">1. Umspannwerk Nähe</h3>
                            <LinkButton href={links.flosmPowergridUrl} label="FLOSM Öffnen" color="indigo" />
                        </div>
                        <div className="grid grid-cols-5 gap-2">
                            {['sehr_schlecht', 'schlecht', 'okay', 'gut', 'sehr_gut'].map((val) => (
                                <button
                                    key={val}
                                    type="button"
                                    onClick={() => updateField('substation_proximity', val)}
                                    className={clsx(
                                        "p-3 text-sm rounded border text-center transition-all capitalize font-medium",
                                        formData.substation_proximity === val
                                            ? "bg-indigo-600 text-white border-indigo-600 shadow-md ring-2 ring-indigo-200"
                                            : "bg-white text-gray-700 border-gray-300 hover:bg-gray-50"
                                    )}
                                >
                                    {val.replace('_', ' ')}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* 2. Solar Potential */}
                    <div className="bg-white shadow rounded-lg p-6">
                        <div className="flex justify-between items-start mb-4 border-b pb-2">
                            <h3 className="text-lg font-semibold">2. Solar Potential</h3>
                            <LinkButton href={links.eoSolarUrl} label="EO Solar Öffnen" color="orange" />
                        </div>
                        <div className="max-w-xs">
                            <label className="block text-sm font-medium text-gray-700 mb-1">Jahresertrag (kWh/kWp)</label>
                            <input
                                type="number"
                                value={formData.solar_potential_kwh_per_kwp || ''}
                                onChange={(e) => updateField('solar_potential_kwh_per_kwp', e.target.value)}
                                className="w-full p-2 border rounded"
                                placeholder="z.B. 1050"
                            />
                        </div>
                    </div>

                    {/* 3. Dachfläche */}
                    <div className="bg-white shadow rounded-lg p-6">
                        <div className="flex justify-between items-start mb-4 border-b pb-2">
                            <h3 className="text-lg font-semibold">3. Dachfläche</h3>
                            <LinkButton href={links.googleMapsUrl} label="Google Satellit" color="blue" />
                        </div>
                        <div className="flex items-end gap-4">
                            <div className="flex-1 max-w-xs">
                                <label className="block text-sm font-medium text-gray-700 mb-1">Geschätzte Fläche (m²)</label>
                                <input
                                    type="number"
                                    value={formData.roof_size_m2 || ''}
                                    onChange={(e) => updateField('roof_size_m2', e.target.value)}
                                    className="w-full p-2 border rounded"
                                />
                            </div>
                            <button
                                type="button"
                                onClick={() => updateField('roof_size_approved', !formData.roof_size_approved)}
                                className={clsx(
                                    "px-4 py-2 rounded text-sm font-medium border transition-colors h-[42px]",
                                    formData.roof_size_approved ? "bg-green-100 border-green-400 text-green-800" : "bg-gray-50 border-gray-300 text-gray-600 hover:bg-gray-100"
                                )}>
                                {formData.roof_size_approved ? "✓ Größe Bestätigt" : "Größe Bestätigen"}
                            </button>
                        </div>
                    </div>

                    {/* 4. PV Status */}
                    <div className="bg-white shadow rounded-lg p-6">
                        <div className="flex justify-between items-start mb-4 border-b pb-2">
                            <h3 className="text-lg font-semibold">4. PV Status</h3>
                            <LinkButton href={links.mastrUrl} label="MaStR Prüfen" color="yellow" />
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            {[
                                { val: 'not_existing', label: 'Nicht Vorhanden', desc: 'Keine PV gefunden' },
                                { val: 'existing_storage', label: 'Vorhanden - Potential Speicher', desc: 'Altanlage, Nachrüstung möglich' },
                                { val: 'existing_other', label: 'Vorhanden - Kein Potential', desc: 'Neuanlage / irrelevant' },
                                { val: 'unklar', label: 'Unklar', desc: 'Weitere Prüfung nötig' }
                            ].map((opt) => (
                                <button
                                    key={opt.val}
                                    type="button"
                                    onClick={() => updateField('pv_existing', opt.val)}
                                    className={clsx(
                                        "p-3 rounded border text-left transition-all",
                                        formData.pv_existing === opt.val ? "bg-blue-50 border-blue-500 ring-2 ring-blue-200" : "bg-white border-gray-200 hover:border-blue-300"
                                    )}>
                                    <div className="font-semibold text-gray-900">{opt.label}</div>
                                    <div className="text-xs text-gray-500">{opt.desc}</div>
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* 5. Kontakt & Notizen */}
                    <div className="bg-white shadow rounded-lg p-6">
                        <h3 className="text-lg font-semibold mb-4 border-b pb-2">5. Kontakt & Notizen</h3>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Telefon</label>
                                <div className="flex">
                                    <input name="phone" value={formData.phone || ''} onChange={(e) => updateField('phone', e.target.value)} className="flex-1 p-2 border rounded-l" placeholder="Nicht gesetzt" />
                                    <a href={links.phoneSearchUrl} target="_blank" rel="noreferrer" className="px-3 py-2 bg-gray-100 border border-l-0 rounded-r text-gray-600 flex items-center">🔍</a>
                                </div>
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">Webseite</label>
                                <div className="flex">
                                    <input name="website" value={formData.website || ''} onChange={(e) => updateField('website', e.target.value)} className="flex-1 p-2 border rounded-l" placeholder="Nicht gesetzt" />
                                    <a href={links.websiteSearchUrl} target="_blank" rel="noreferrer" className="px-3 py-2 bg-gray-100 border border-l-0 rounded-r text-gray-600 flex items-center">🔍</a>
                                </div>
                            </div>
                        </div>
                        <div className="mb-4">
                            <label className="block text-sm font-medium text-gray-700 mb-1">Branche</label>
                            <select
                                name="industry"
                                value={formData.industry || ''}
                                onChange={(e) => updateField('industry', e.target.value)}
                                className="w-full p-2 border rounded bg-white"
                            >
                                <option value="">Branche wählen...</option>
                                <option value="Logistics">Logistik</option>
                                <option value="Manufacturing">Produktion</option>
                                <option value="Retail">Handel</option>
                                <option value="Energy">Energie</option>
                                <option value="Technology">Technologie</option>
                                <option value="Food">Lebensmittel</option>
                                <option value="Agriculture">Landwirtschaft</option>
                                <option value="Automotive">Automobil</option>
                                <option value="Construction">Bau</option>
                                <option value="Other">Andere</option>
                            </select>
                        </div>
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-1">Notizen</label>
                            <textarea rows={4} value={formData.notes || ''} onChange={(e) => updateField('notes', e.target.value)} className="w-full p-2 border rounded" placeholder="Notizen hinzufügen..." />
                        </div>
                    </div>
                </form>
            </div>

            {/* Sticky Footer */}
            <div className="sticky bottom-0 bg-gray-50 border-t p-4 shadow-lg z-50">
                <div className="container mx-auto flex justify-end gap-3 max-w-5xl">
                    <button type="button" className="text-gray-600 hover:text-gray-800 font-medium px-4" onClick={() => window.history.back()}>Abbrechen</button>
                    <div className="flex gap-2">
                        {(hasPrev || hasNext) && (
                            <div className="flex mr-4 bg-white border rounded-lg p-1">
                                <button
                                    type="button"
                                    onClick={() => saveAndAction(false, onPrev)}
                                    disabled={!hasPrev || submitting}
                                    className="px-3 py-1 rounded hover:bg-gray-100 transition-colors disabled:opacity-30"
                                >◀ Speichern & Zurück</button>
                                <button
                                    type="button"
                                    onClick={() => saveAndAction(false, onNext)}
                                    disabled={!hasNext || submitting}
                                    className="px-3 py-1 rounded hover:bg-gray-100 transition-colors disabled:opacity-30"
                                >Speichern & Weiter ▶</button>
                            </div>
                        )}
                        <button
                            type="submit"
                            form="lead-form"
                            disabled={submitting}
                            className="text-white bg-blue-700 hover:bg-blue-800 font-bold rounded-lg text-lg px-8 py-2 shadow-sm"
                        >
                            {submitting ? 'Speichert...' : 'Speichern & Fertig'}
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default LeadForm;
