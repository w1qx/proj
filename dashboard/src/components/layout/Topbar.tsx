import { useAuthStore } from '@/store/authStore';
import { useAlertStore } from '@/store/alertStore';
import { useNavigate } from 'react-router-dom';
import { Bell, Search, Activity } from 'lucide-react';

export default function Topbar() {
    const user = useAuthStore((s) => s.user);
    const unread = useAlertStore((s) => s.unreadCount);
    const navigate = useNavigate();

    return (
        <header className="h-[52px] bg-[#0d1117]/80 backdrop-blur-xl border-b border-white/[0.04] flex items-center justify-between px-6 sticky top-0 z-20">
            {/* Left */}
            <div className="flex items-center gap-3">
                <div className="flex items-center gap-2 text-[11px] text-gray-600">
                    <Activity className="w-3 h-3 text-emerald-500" strokeWidth={2} />
                    <span className="text-emerald-500/80">System Online</span>
                </div>
            </div>

            {/* Center search */}
            <div className="hidden md:flex items-center gap-2 bg-white/[0.03] border border-white/[0.04] rounded-lg px-3 py-1.5 w-[280px]">
                <Search className="w-3.5 h-3.5 text-gray-600" strokeWidth={1.5} />
                <input type="text" placeholder="Search drones, alerts..."
                    className="bg-transparent text-[12px] text-gray-400 placeholder-gray-600 w-full outline-none" />
                <kbd className="text-[9px] text-gray-700 bg-white/[0.04] rounded px-1.5 py-0.5 font-mono">/</kbd>
            </div>

            {/* Right */}
            <div className="flex items-center gap-2">
                <button onClick={() => navigate('/alerts')}
                    className="relative p-2 rounded-lg hover:bg-white/[0.04] transition-colors">
                    <Bell className="w-4 h-4 text-gray-500" strokeWidth={1.5} />
                    {unread > 0 && (
                        <span className="absolute top-1 right-1 w-2 h-2 bg-red-500 rounded-full ring-2 ring-[#0d1117]" />
                    )}
                </button>

                <div className="w-px h-5 bg-white/[0.06] mx-1" />

                <div className="flex items-center gap-2">
                    <div className="w-6 h-6 rounded-full bg-gradient-to-br from-gray-700 to-gray-800 flex items-center justify-center text-[9px] font-semibold text-gray-400 ring-1 ring-white/[0.06]">
                        {user?.username?.charAt(0).toUpperCase() || '?'}
                    </div>
                    <span className="text-[12px] text-gray-500 hidden sm:inline">{user?.username}</span>
                </div>
            </div>
        </header>
    );
}
