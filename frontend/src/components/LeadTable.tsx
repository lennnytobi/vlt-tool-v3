import React from 'react';
import { Link } from 'react-router-dom';
import { Lead } from '../api';
import clsx from 'clsx';

interface LeadTableProps {
    leads: Lead[];
}

const LeadTable: React.FC<LeadTableProps> = ({ leads }) => {
    return (
        <div className="overflow-x-auto shadow-md sm:rounded-lg">
            <table className="w-full text-sm text-left text-gray-500">
                <thead className="text-xs text-gray-700 uppercase bg-gray-50">
                    <tr>
                        <th scope="col" className="px-6 py-3">Name</th>
                        <th scope="col" className="px-6 py-3">Address</th>
                        <th scope="col" className="px-6 py-3">Status</th>
                        <th scope="col" className="px-6 py-3">Score</th>
                        <th scope="col" className="px-6 py-3 text-right">Action</th>
                    </tr>
                </thead>
                <tbody>
                    {leads.map((lead) => (
                        <tr key={lead.id} className="bg-white border-b hover:bg-gray-50 transition-colors">
                            <td className="px-6 py-4 font-medium text-gray-900 whitespace-nowrap">
                                {lead.name}
                            </td>
                            <td className="px-6 py-4 truncate max-w-xs">{lead.address || '-'}</td>
                            <td className="px-6 py-4">
                                <span className={clsx(
                                    "px-2 py-1 rounded-full text-xs font-semibold",
                                    lead.status === 'fertig' ? "bg-green-100 text-green-800" : "bg-yellow-100 text-yellow-800"
                                )}>
                                    {lead.status.toUpperCase()}
                                </span>
                            </td>
                            <td className="px-6 py-4 font-semibold text-gray-900">
                                {lead.score}
                            </td>
                            <td className="px-6 py-4 text-right">
                                <Link
                                    to={`/leads/${lead.id}`}
                                    className="text-white bg-blue-600 hover:bg-blue-700 focus:ring-4 focus:ring-blue-300 font-medium rounded-lg text-sm px-4 py-2 focus:outline-none"
                                >
                                    Edit
                                </Link>
                            </td>
                        </tr>
                    ))}
                    {leads.length === 0 && (
                        <tr>
                            <td colSpan={5} className="px-6 py-8 text-center text-gray-400">
                                No leads found matching criteria.
                            </td>
                        </tr>
                    )}
                </tbody>
            </table>
        </div>
    );
};

export default LeadTable;
