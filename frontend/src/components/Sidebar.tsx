import { Link, useLocation } from 'react-router-dom';
import clsx from 'clsx';
import { useState } from 'react';

const Sidebar = () => {
    const location = useLocation();
    const [collapsed, setCollapsed] = useState(false);

    const navItems = [
        { path: '/', label: 'Analytics', icon: '📊' },
        { path: '/leads', label: 'Lead Liste', icon: '📋' },
        { path: '/generator', label: 'Lead Import', icon: '⚡' },
    ];

    return (
        <div className={clsx(
            "h-screen bg-gray-900 text-white flex flex-col transition-all duration-300",
            collapsed ? "w-16" : "w-64"
        )}>
            <div className="p-4 flex items-center justify-between border-b border-gray-700 h-16">
                {!collapsed && <span className="font-bold text-lg tracking-wider">VLT TOOL</span>}
                <button
                    onClick={() => setCollapsed(!collapsed)}
                    className="p-1 hover:bg-gray-800 rounded"
                >
                    {collapsed ? '▶' : '◀'}
                </button>
            </div>

            <nav className="flex-1 p-2 space-y-2 mt-4">
                {navItems.map((item) => {
                    const isActive = location.pathname === item.path;
                    return (
                        <Link
                            key={item.path}
                            to={item.path}
                            className={clsx(
                                "flex items-center gap-3 p-3 rounded-lg transition-colors",
                                isActive
                                    ? "bg-blue-600 text-white shadow-lg"
                                    : "text-gray-300 hover:bg-gray-800 hover:text-white"
                            )}
                            title={collapsed ? item.label : undefined}
                        >
                            <span className="text-xl">{item.icon}</span>
                            {!collapsed && <span className="font-medium whitespace-nowrap">{item.label}</span>}
                        </Link>
                    );
                })}
            </nav>

            <div className="p-4 border-t border-gray-700 text-xs text-gray-500 text-center">
                {!collapsed && "VLT v3.0"}
            </div>
        </div>
    );
};

export default Sidebar;
