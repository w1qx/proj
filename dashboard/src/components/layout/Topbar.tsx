import { NavLink, useNavigate, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuthStore } from '@/store/authStore';
import { useAlertStore } from '@/store/alertStore';
import {
    LayoutDashboard,
    Radar,
    Target,
    Bell,
    Radio,
    Settings,
    LogOut,
    Search,
    Hexagon
} from 'lucide-react';

export default function Topbar() {
    const { t, i18n } = useTranslation();

    const navItems = [
        { to: '/', label: t('nav.dashboard'), icon: LayoutDashboard },
        { to: '/drones', label: t('nav.drones'), icon: Radar },
        { to: '/missions', label: t('nav.missions'), icon: Target },
        { to: '/alerts', label: t('nav.alerts'), icon: Bell },
        { to: '/monitor', label: t('nav.monitor'), icon: Radio },
    ];
    const user = useAuthStore((s) => s.user);
    const logout = useAuthStore((s) => s.logout);
    const unread = useAlertStore((s) => s.unreadCount);
    const navigate = useNavigate();
    const location = useLocation();

    const isActive = (path: string) =>
        location.pathname === path || (path !== '/' && location.pathname.startsWith(path));

    return (
        <header className="card-glass h-[72px] flex flex-col md:flex-row items-center justify-between px-6 xl:px-8 shadow-sm">
            {/* Left: Brand */}
            <div className="flex items-center gap-4">
                <div className="flex items-center">
                    <img
                        src="/assets/logo.png"
                        alt="DroneGuard Logo"
                        className="h-[72px] w-auto object-contain transform scale-125 origin-left mix-blend-multiply"
                    />
                </div>

                <div className="hidden lg:flex items-center gap-2 bg-white/50 border border-white/60 rounded-full px-4 py-2 w-[240px] shadow-sm ms-6">
                    <Search className="w-4 h-4 text-slate-400" strokeWidth={2} />
                    <input type="text" placeholder={t('topbar.search_placeholder')}
                        className="bg-transparent text-[13px] text-slate-700 placeholder-slate-400 w-full outline-none font-medium ms-2" />
                </div>
            </div>

            {/* Center: Navigation Icons */}
            <nav className="hidden md:flex items-center gap-2 bg-white/40 border border-white/50 backdrop-blur-md rounded-full px-3 py-2 shadow-sm absolute left-1/2 -translate-x-1/2">
                {navItems.map(({ to, label, icon: Icon }) => {
                    const active = isActive(to);
                    return (
                        <NavLink
                            key={to}
                            to={to}
                            title={label}
                            className={`relative p-2.5 rounded-full transition-all duration-300 ${active
                                ? 'bg-white shadow-sm text-slate-800'
                                : 'text-slate-400 hover:text-slate-700 hover:bg-white/60'
                                }`}
                        >
                            <Icon className="w-4 h-4" strokeWidth={active ? 2.5 : 2} />
                            {/* Alert Notification Badge */}
                            {to === '/alerts' && unread > 0 && (
                                <span className="absolute top-1 right-1 w-2.5 h-2.5 bg-emerald-500 rounded-full ring-2 ring-white" />
                            )}
                        </NavLink>
                    );
                })}

                {user?.role === 'admin' && (
                    <>
                        <div className="w-px h-6 bg-slate-200 mx-1" />
                        <NavLink
                            to="/settings"
                            title={t('nav.settings')}
                            className={`p-2.5 rounded-full transition-all duration-300 ${isActive('/settings')
                                ? 'bg-white shadow-sm text-slate-800'
                                : 'text-slate-400 hover:text-slate-700 hover:bg-white/60'
                                }`}
                        >
                            <Settings className="w-4 h-4" strokeWidth={isActive('/settings') ? 2.5 : 2} />
                        </NavLink>
                    </>
                )}
            </nav>

            {/* Right: User Profile */}
            <div className="flex items-center gap-4">
                <div className="flex items-center gap-3">
                    <span className="text-[11px] font-bold text-slate-500 uppercase tracking-widest hidden sm:inline">
                        {user?.username || t('topbar.operator')}
                    </span>
                    <div className="w-9 h-9 rounded-full bg-gradient-to-br from-slate-200 to-slate-300 flex items-center justify-center text-[12px] font-bold text-slate-600 shadow-sm border border-white/60 overflow-hidden">
                        {/* Placeholder avatar image mimicking the screenshot */}
                        {user?.username?.charAt(0).toUpperCase() || '?'}
                    </div>

                    <button
                        onClick={() => i18n.changeLanguage(i18n.language.startsWith('ar') ? 'en' : 'ar')}
                        className="text-[11px] font-bold px-3 py-1 ms-1 border border-slate-300 rounded-full text-slate-500 hover:text-slate-700 hover:bg-white/60 transition-all uppercase tracking-widest"
                    >
                        {t('topbar.language')}
                    </button>

                    <button
                        onClick={logout}
                        className="p-2 ms-1 rounded-full text-slate-400 hover:text-red-500 hover:bg-white/60 transition-all"
                        title={t('topbar.logout')}
                    >
                        <LogOut className="w-4 h-4" strokeWidth={2} />
                    </button>
                </div>
            </div>
        </header>
    );
}
