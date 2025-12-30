import React, { useEffect, useState } from 'react';
import { getStats, Stats } from '../api';
import {
    BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
    PieChart, Pie, Cell
} from 'recharts';
import clsx from 'clsx';

// "Stages of Blue" Palette
const COLORS = [
    '#1e3a8a', // Dark Blue
    '#2563eb', // Blue
    '#60a5fa', // Light Blue
    '#93c5fd', // Lighter Blue
    '#bfdbfe', // Pale Blue
];

const Dashboard = () => {
    const [stats, setStats] = useState<Stats | null>(null);

    useEffect(() => {
        getStats().then(setStats).catch(console.error);
    }, []);

    if (!stats) return <div className="p-8 text-center text-gray-500">Loading Analytics...</div>;

    // --- Data Prep ---
    const roofData = Object.entries(stats.roof_distribution).map(([name, value]) => ({ name, value }));
    const scoreData = Object.entries(stats.score_distribution).map(([name, value]) => ({ name, value }));
    const industryData = Object.entries(stats.top_industries).map(([name, value]) => ({ name, value }));
    const typeData = stats.lead_type_distribution
        ? Object.entries(stats.lead_type_distribution).map(([name, value]) => ({ name, value }))
        : [];

    // Calculate Percentages for Progress Bars
    const donePct = stats.total_leads > 0 ? (stats.done_leads / stats.total_leads) * 100 : 0;

    // Coverage Data (Just values for custom bars)
    const coverage = [
        { label: 'Phone Number', value: stats.coverage.phone },
        { label: 'Website', value: stats.coverage.website },
        { label: 'Industry Tag', value: stats.coverage.industry },
    ];

    return (
        <div className="space-y-6 p-6 bg-slate-50 min-h-screen font-sans text-slate-800">
            <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Analytics Dashboard</h1>

            {/* Top Row: Key Metrics & Status */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

                {/* 1. Total Leads & Status Progress */}
                <div className="bg-white p-8 rounded-2xl shadow-sm border border-slate-100 flex flex-col justify-center">
                    <div className="flex items-end justify-between mb-2">
                        <div>
                            <div className="text-sm font-bold text-blue-500 uppercase tracking-wider mb-1">Total Leads</div>
                            <div className="text-5xl font-black text-slate-900">{stats.total_leads}</div>
                        </div>
                        <div className="text-right">
                            <span className="text-sm font-medium text-slate-500">Finished</span>
                            <div className="text-2xl font-bold text-blue-600">{stats.done_leads} <span className="text-base text-slate-400">/ {stats.total_leads}</span></div>
                        </div>
                    </div>

                    {/* Status Progress Bar */}
                    <div className="mt-6">
                        <div className="flex justify-between text-xs font-semibold text-slate-500 mb-2">
                            <span>Progress</span>
                            <span>{donePct.toFixed(1)}%</span>
                        </div>
                        <div className="w-full bg-slate-100 rounded-full h-4 overflow-hidden">
                            <div
                                className="bg-gradient-to-r from-blue-600 to-blue-400 h-4 rounded-full transition-all duration-1000 ease-out"
                                style={{ width: `${donePct}% ` }}
                            />
                        </div>
                        <div className="mt-2 text-xs text-slate-400 text-right">
                            {stats.open_leads} Open Leads remaining
                        </div>
                    </div>
                </div>

                {/* 2. Data Coverage Indicators */}
                <div className="bg-white p-8 rounded-2xl shadow-sm border border-slate-100 flex flex-col justify-center space-y-6">
                    <h3 className="text-sm font-bold text-blue-500 uppercase tracking-wider mb-2">Data Quality</h3>
                    {coverage.map((item) => (
                        <div key={item.label}>
                            <div className="flex justify-between text-sm font-medium text-slate-700 mb-1">
                                <span>{item.label}</span>
                                <span className="text-blue-600">{item.value.toFixed(1)}%</span>
                            </div>
                            <div className="w-full bg-slate-100 rounded-full h-2.5">
                                <div
                                    className="bg-blue-500 h-2.5 rounded-full transition-all duration-1000"
                                    style={{ width: `${item.value}% `, opacity: 0.8 }}
                                />
                            </div>
                        </div>
                    ))}
                </div>
            </div>

            {/* Middle Row: Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

                {/* 3. Top Industries (Pie) */}
                <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
                    <h3 className="text-lg font-bold text-slate-800 mb-6">Top Industries</h3>
                    <div className="h-64">
                        <ResponsiveContainer width="100%" height="100%">
                            <PieChart>
                                <Pie
                                    data={industryData}
                                    cx="50%"
                                    cy="50%"
                                    innerRadius={60}
                                    outerRadius={80}
                                    paddingAngle={5}
                                    dataKey="value"
                                >
                                    {industryData.map((entry, index) => (
                                        <Cell key={`cell - ${index} `} fill={COLORS[index % COLORS.length]} />
                                    ))}
                                </Pie>
                                <Tooltip contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                            </PieChart>
                        </ResponsiveContainer>
                        <div className="flex flex-wrap justify-center gap-2 mt-4">
                            {industryData.slice(0, 5).map((entry, index) => (
                                <div key={entry.name} className="flex items-center text-xs text-slate-500">
                                    <span className="w-2 h-2 rounded-full mr-1" style={{ backgroundColor: COLORS[index % COLORS.length] }}></span>
                                    {entry.name}
                                </div>
                            ))}
                        </div>
                    </div>
                </div>

                {/* 4. Roof Size (Bar) */}
                <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
                    <h3 className="text-lg font-bold text-slate-800 mb-6">Roof Size (&gt;1000m²)</h3>
                    <div className="h-64">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={roofData}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#64748B' }} axisLine={false} tickLine={false} />
                                <Tooltip cursor={{ fill: '#F1F5F9' }} contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                                <Bar dataKey="value" fill="#3B82F6" radius={[4, 4, 0, 0]}>
                                    {roofData.map((entry, index) => (
                                        <Cell key={`cell - ${index} `} fill={COLORS[1]} />
                                    ))}
                                </Bar>
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                </div>


                {/* 5. Lead Types (Bar) */}
                <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
                    <h3 className="text-lg font-bold text-slate-800 mb-6">Lead Types</h3>
                    <div className="h-64">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={typeData}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#64748B' }} axisLine={false} tickLine={false} />
                                <Tooltip cursor={{ fill: '#F1F5F9' }} contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                                <Bar dataKey="value" fill="#3B82F6" radius={[4, 4, 0, 0]}>
                                    {typeData.map((entry, index) => (
                                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                                    ))}
                                </Bar>
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                </div>

                {/* 6. Score Distribution (Bar) */}
                <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
                    <h3 className="text-lg font-bold text-slate-800 mb-6">Score (Finished)</h3>
                    <div className="h-64">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={scoreData}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#64748B' }} axisLine={false} tickLine={false} />
                                <Tooltip cursor={{ fill: '#F1F5F9' }} contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
                                <Bar dataKey="value" fill="#1E40AF" radius={[4, 4, 0, 0]}>
                                    {scoreData.map((entry, index) => (
                                        <Cell key={`cell - ${index} `} fill={COLORS[0]} />
                                    ))}
                                </Bar>
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                </div>

            </div>

            {/* Bottom Row: Full Industry List */}
            <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
                <h3 className="text-lg font-bold text-slate-800 mb-6">Detailed Industry Breakdown</h3>
                <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4 max-h-96 overflow-y-auto pr-2">
                    {stats.all_industries && Object.entries(stats.all_industries).map(([name, count]) => (
                        <div key={name} className="flex justify-between items-center p-3 bg-slate-50 rounded-lg border border-slate-100/50 hover:bg-blue-50 transition-colors">
                            <span className="text-sm font-medium text-slate-700 truncate mr-2" title={name}>{name}</span>
                            <span className="text-xs font-bold text-blue-600 bg-blue-100 px-2 py-1 rounded-full">{count}</span>
                        </div>
                    ))}
                    {(!stats.all_industries || Object.keys(stats.all_industries).length === 0) && (
                        <div className="col-span-full text-center text-slate-400 py-8 italic">No industry data available</div>
                    )}
                </div>
            </div>
        </div >
    );
};

export default Dashboard;
