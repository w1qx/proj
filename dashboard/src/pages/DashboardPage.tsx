import { useEffect, useState } from 'react';
import api from '@/services/api';
import type { StatsResponse } from '@/types/api';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';
import { Radar, Target, AlertTriangle, Battery, TrendingUp } from 'lucide-react';

const COLORS = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#3b82f6'];

function StatCard({ label, value, icon: Icon, color }: { label: string; value: string | number; icon: any; color: string }) {
    return (
        <div className="card group hover:border-white/[0.08] transition-all duration-200">
            <div className="flex items-center justify-between mb-3">
                <div className={`w-9 h-9 rounded-lg flex items-center justify-center ${color}`}>
                    <Icon className="w-[18px] h-[18px]" strokeWidth={1.5} />
                </div>
                <TrendingUp className="w-3.5 h-3.5 text-gray-700 group-hover:text-gray-500 transition-colors" strokeWidth={1.5} />
            </div>
            <div className="text-[22px] font-semibold text-white tracking-tight">{value}</div>
            <div className="text-[11px] text-gray-500 mt-0.5 tracking-wide">{label}</div>
        </div>
    );
}

export default function DashboardPage() {
    const [stats, setStats] = useState<StatsResponse | null>(null);
    const [period, setPeriod] = useState<'daily' | 'weekly' | 'monthly'>('daily');

    useEffect(() => {
        api.get<StatsResponse>('/statistics', { params: { period } }).then((r) => setStats(r.data)).catch(() => { });
    }, [period]);

    const severityData = stats ? Object.entries(stats.alerts_by_severity).map(([name, value]) => ({ name, value })) : [];
    const ruleData = stats ? Object.entries(stats.alerts_by_rule).map(([name, value]) => ({ name, value })) : [];

    return (
        <div className="space-y-6 animate-fade-in">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-[18px] font-semibold text-white tracking-tight">Dashboard</h1>
                    <p className="text-[12px] text-gray-600 mt-0.5">System overview and real-time statistics</p>
                </div>
                <div className="flex gap-0.5 bg-white/[0.03] border border-white/[0.04] rounded-lg p-0.5">
                    {(['daily', 'weekly', 'monthly'] as const).map((p) => (
                        <button key={p} onClick={() => setPeriod(p)}
                            className={`px-3 py-1.5 rounded-md text-[11px] font-medium transition-all ${period === p ? 'bg-blue-600/20 text-blue-400' : 'text-gray-600 hover:text-gray-400'
                                }`}>
                            {p.charAt(0).toUpperCase() + p.slice(1)}
                        </button>
                    ))}
                </div>
            </div>

            {/* Stats */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                <StatCard icon={Radar} label="Active Drones" value={stats?.active_drones ?? '—'} color="bg-blue-500/10 text-blue-400" />
                <StatCard icon={Target} label="Active Missions" value={stats?.active_missions ?? '—'} color="bg-emerald-500/10 text-emerald-400" />
                <StatCard icon={AlertTriangle} label="Total Alerts" value={stats?.total_alerts ?? '—'} color="bg-red-500/10 text-red-400" />
                <StatCard icon={Battery} label="Avg Battery" value={stats?.avg_battery ? `${stats.avg_battery}%` : '—'} color="bg-amber-500/10 text-amber-400" />
            </div>

            {/* Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                <div className="card">
                    <h3 className="text-[12px] font-medium text-gray-500 uppercase tracking-wider mb-4">Alerts by Rule</h3>
                    <ResponsiveContainer width="100%" height={220}>
                        <BarChart data={ruleData} barCategoryGap="20%">
                            <XAxis dataKey="name" tick={{ fill: '#4b5563', fontSize: 10 }} axisLine={false} tickLine={false} />
                            <YAxis tick={{ fill: '#4b5563', fontSize: 10 }} axisLine={false} tickLine={false} width={30} />
                            <Tooltip contentStyle={{ background: '#1a1f2e', border: '1px solid rgba(255,255,255,.06)', borderRadius: 10, color: '#e5e7eb', fontSize: 12 }} cursor={{ fill: 'rgba(255,255,255,.02)' }} />
                            <Bar dataKey="value" fill="#3b82f6" radius={[6, 6, 0, 0]} />
                        </BarChart>
                    </ResponsiveContainer>
                </div>

                <div className="card">
                    <h3 className="text-[12px] font-medium text-gray-500 uppercase tracking-wider mb-4">Alerts by Severity</h3>
                    <ResponsiveContainer width="100%" height={220}>
                        <PieChart>
                            <Pie data={severityData} cx="50%" cy="50%" innerRadius={55} outerRadius={80}
                                dataKey="value" nameKey="name" paddingAngle={4} strokeWidth={0}>
                                {severityData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                            </Pie>
                            <Tooltip contentStyle={{ background: '#1a1f2e', border: '1px solid rgba(255,255,255,.06)', borderRadius: 10, color: '#e5e7eb', fontSize: 12 }} />
                        </PieChart>
                    </ResponsiveContainer>
                    <div className="flex flex-wrap gap-4 justify-center mt-1">
                        {severityData.map((d, i) => (
                            <div key={d.name} className="flex items-center gap-1.5 text-[10px] text-gray-500">
                                <div className="w-2 h-2 rounded-full" style={{ background: COLORS[i % COLORS.length] }} />
                                {d.name}: {d.value}
                            </div>
                        ))}
                    </div>
                </div>
            </div>

            {/* Top detections */}
            {stats?.top_detection_types && stats.top_detection_types.length > 0 && (
                <div className="card">
                    <h3 className="text-[12px] font-medium text-gray-500 uppercase tracking-wider mb-4">Top Detection Types</h3>
                    <div className="space-y-3">
                        {stats.top_detection_types.map((d) => {
                            const max = stats.top_detection_types[0].count;
                            return (
                                <div key={d.type} className="flex items-center gap-3">
                                    <span className="text-[12px] text-gray-400 w-24 truncate font-mono">{d.type}</span>
                                    <div className="flex-1 h-1.5 bg-white/[0.03] rounded-full overflow-hidden">
                                        <div className="h-full bg-gradient-to-r from-blue-600 to-blue-400 rounded-full transition-all duration-500" style={{ width: `${(d.count / max) * 100}%` }} />
                                    </div>
                                    <span className="text-[11px] text-gray-600 w-10 text-right font-mono">{d.count}</span>
                                </div>
                            );
                        })}
                    </div>
                </div>
            )}
        </div>
    );
}
