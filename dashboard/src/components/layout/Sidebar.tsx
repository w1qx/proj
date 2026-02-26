import { NavLink, useLocation } from 'react-router-dom';
import { useAuthStore } from '@/store/authStore';
import { useAlertStore } from '@/store/alertStore';
import {
    LayoutDashboard, Radar, Target, Bell, Radio,
    Settings, Shield, LogOut,
} from 'lucide-react';

const navItems = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/drones', label: 'Drones', icon: Radar },
    { to: '/missions', label: 'Missions', icon: Target },
    { to: '/alerts', label: 'Alerts', icon: Bell },
    { to: '/monitor', label: 'Live Monitor', icon: Radio },
];

const adminItems = [
    { to: '/settings', label: 'Settings', icon: Settings },
];

export default function Sidebar() {
    const user = useAuthStore((s) => s.user);
    const logout = useAuthStore((s) => s.logout);
    const unread = useAlertStore((s) => s.unreadCount);
    const location = useLocation();

    const isActive = (path: string) =>
        location.pathname === path || (path !== '/' && location.pathname.startsWith(path));

    return (
        <aside className="fixed left-0 top-0 bottom-0 w-[220px] bg-[#0d1117] border-r border-white/[0.04] flex flex-col z-30">
            {/* Logo */}
            <div className="flex items-center gap-3 px-5 h-[60px] border-b border-white/[0.04]">
                <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-blue-700 flex items-center justify-center shadow-lg shadow-blue-600/10">
                    <Shield className="w-4 h-4 text-white" strokeWidth={1.5} />
                </div>
                <div>
                    <div className="text-[13px] font-semibold text-white tracking-tight">DroneGuard</div>
                    <div className="text-[9px] text-gray-600 uppercase tracking-[0.15em]">Command Center</div>
                </div>
            </div>

            {/* Navigation */}
            <nav className="flex-1 px-3 py-5 space-y-0.5 overflow-y-auto">
                <div className="text-[9px] text-gray-600 uppercase tracking-[0.15em] font-medium px-3 mb-3">Operations</div>
                {navItems.map(({ to, label, icon: Icon }) => (
                    <NavLink key={to} to={to}
                        className={`flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] transition-all duration-150 group ${isActive(to)
                                ? 'bg-blue-600/10 text-blue-400'
                                : 'text-gray-500 hover:bg-white/[0.03] hover:text-gray-300'
                            }`}>
                        <Icon className={`w-[16px] h-[16px] ${isActive(to) ? 'text-blue-400' : 'text-gray-600 group-hover:text-gray-400'}`} strokeWidth={1.5} />
                        <span className="font-medium">{label}</span>
                        {to === '/alerts' && unread > 0 && (
                            <span className="ml-auto min-w-[18px] h-[18px] bg-red-500 text-white text-[9px] font-bold rounded-full flex items-center justify-center px-1">
                                {unread > 99 ? '99+' : unread}
                            </span>
                        )}
                    </NavLink>
                ))}

                {user?.role === 'admin' && (
                    <>
                        <div className="text-[9px] text-gray-600 uppercase tracking-[0.15em] font-medium px-3 mt-6 mb-3">System</div>
                        {adminItems.map(({ to, label, icon: Icon }) => (
                            <NavLink key={to} to={to}
                                className={`flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] transition-all duration-150 group ${isActive(to)
                                        ? 'bg-blue-600/10 text-blue-400'
                                        : 'text-gray-500 hover:bg-white/[0.03] hover:text-gray-300'
                                    }`}>
                                <Icon className={`w-[16px] h-[16px] ${isActive(to) ? 'text-blue-400' : 'text-gray-600 group-hover:text-gray-400'}`} strokeWidth={1.5} />
                                <span className="font-medium">{label}</span>
                            </NavLink>
                        ))}
                    </>
                )}
            </nav>

            {/* User footer */}
            <div className="px-3 py-3 border-t border-white/[0.04]">
                <div className="flex items-center gap-3 px-2">
                    <div className="w-7 h-7 rounded-full bg-gradient-to-br from-gray-700 to-gray-800 flex items-center justify-center text-[10px] font-semibold text-gray-400 ring-1 ring-white/[0.06]">
                        {user?.username?.charAt(0).toUpperCase() || '?'}
                    </div>
                    <div className="flex-1 min-w-0">
                        <div className="text-[12px] font-medium text-gray-300 truncate">{user?.username || 'Operator'}</div>
                        <div className="text-[9px] text-gray-600 uppercase tracking-wider">{user?.role || 'operator'}</div>
                    </div>
                    <button onClick={logout} className="p-1.5 rounded-md text-gray-600 hover:text-red-400 hover:bg-red-500/5 transition-all" title="Sign out">
                        <LogOut className="w-3.5 h-3.5" strokeWidth={1.5} />
                    </button>
                </div>
            </div>
        </aside>
    );
}
