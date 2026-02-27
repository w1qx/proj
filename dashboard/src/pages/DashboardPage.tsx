import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import api from '@/services/api';
import type { StatsResponse } from '@/types/api';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';
import { Radar, Target, AlertTriangle, Battery, TrendingUp } from 'lucide-react';

const COLORS = ['#FF6B9E', '#FF8D7B', '#FFD166', '#06D6A0', '#118AB2'];

function StatCard({ label, value, icon: Icon, color }: { label: string; value: string | number; icon: any; color: string }) {
    return (
        <div className="card-glass group hover:border-white/80 transition-all duration-300">
            <div className="flex items-center justify-between mb-4">
                <div className={`w-10 h-10 rounded-2xl flex items-center justify-center shadow-sm ${color}`}>
                    <Icon className="w-5 h-5" strokeWidth={2} />
                </div>
                <TrendingUp className="w-4 h-4 text-slate-300 group-hover:text-amber-500 transition-colors" strokeWidth={2} />
            </div>
            <div className="text-3xl font-black text-slate-800 tracking-tight">{value}</div>
            <div className="text-xs text-slate-500 mt-1 uppercase tracking-widest font-bold">{label}</div>
        </div>
    );
}

export default function DashboardPage() {
    const { t } = useTranslation();
    const [stats, setStats] = useState<StatsResponse | null>(null);
    const [period, setPeriod] = useState<'daily' | 'weekly' | 'monthly'>('daily');
    const [detectionsPeriod, setDetectionsPeriod] = useState<'daily' | 'weekly' | 'monthly'>('daily');

    useEffect(() => {
        let isMounted = true;
        const fetchStats = () => {
            api.get<StatsResponse>('/statistics', { params: { period, detections_period: detectionsPeriod } })
                .then((r) => { if (isMounted) setStats(r.data); })
                .catch(() => { });
        };

        fetchStats(); // Initial fetch
        const interval = setInterval(fetchStats, 3000); // Poll every 3 seconds

        return () => {
            isMounted = false;
            clearInterval(interval);
        };
    }, [period, detectionsPeriod]);

    const severityData = stats ? Object.entries(stats.alerts_by_severity).map(([name, value]) => ({ name, value })) : [];
    const ruleData = stats ? Object.entries(stats.alerts_by_rule).map(([name, value]) => ({ name, value })) : [];

    return (
        <div className="space-y-8 animate-fade-in max-w-7xl mx-auto">
            {/* Header */}
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
                <div>
                    <h1 className="text-3xl font-black text-slate-800 tracking-tight uppercase">{t('dashboard.title')}</h1>
                    <p className="text-sm text-slate-500 mt-1 font-medium">{t('dashboard.subtitle')}</p>
                </div>
                <div className="flex gap-1 p-1 bg-white/40 backdrop-blur-md border border-white/60 rounded-full shadow-sm w-fit">
                    {([['daily', t('dashboard.period_daily')], ['weekly', t('dashboard.period_weekly')], ['monthly', t('dashboard.period_monthly')]] as const).map(([p, label]) => (
                        <button key={p} onClick={() => setPeriod(p)}
                            className={`px-4 py-2 rounded-full text-xs font-bold uppercase tracking-widest transition-all duration-300 ${period === p
                                ? 'bg-white shadow-sm text-pink-600'
                                : 'text-slate-500 hover:text-slate-800 hover:bg-white/60'
                                }`}>
                            {label}
                        </button>
                    ))}
                </div>
            </div>

            {/* Stats */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
                <StatCard icon={Radar} label={t('dashboard.active_drones')} value={stats?.active_drones ?? '—'} color="bg-blue-100 text-blue-600" />
                <StatCard icon={Target} label={t('dashboard.active_missions')} value={stats?.active_missions ?? '—'} color="bg-emerald-100 text-emerald-600" />
                <StatCard icon={AlertTriangle} label={t('dashboard.total_alerts')} value={stats?.total_alerts ?? '—'} color="bg-pink-100 text-pink-600" />
                <StatCard icon={Battery} label={t('dashboard.avg_battery')} value={stats?.avg_battery ? `${stats.avg_battery}%` : '—'} color="bg-amber-100 text-amber-600" />
            </div>

            {/* Charts */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="card-glass flex flex-col">
                    <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-6">{t('dashboard.alerts_by_rule')}</h3>
                    <div className="flex-1 min-h-[220px]">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={ruleData} barCategoryGap="25%">
                                <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 11, fontWeight: 600 }} axisLine={false} tickLine={false} />
                                <YAxis tick={{ fill: '#64748b', fontSize: 11, fontWeight: 600 }} axisLine={false} tickLine={false} width={30} orientation="right" />
                                <Tooltip
                                    contentStyle={{ background: 'rgba(255,255,255,0.9)', backdropFilter: 'blur(10px)', border: '1px solid rgba(255,255,255,1)', borderRadius: 16, color: '#1e293b', fontSize: 12, fontWeight: 'bold', boxShadow: '0 4px 20px rgba(0,0,0,0.05)' }}
                                    cursor={{ fill: 'rgba(0,0,0,0.02)' }}
                                />
                                <Bar dataKey="value" fill="#FF8D7B" radius={[8, 8, 8, 8]} />
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                </div>

                <div className="card-glass flex flex-col">
                    <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-6">{t('dashboard.alerts_by_severity')}</h3>
                    <div className="flex-1 min-h-[220px]">
                        <ResponsiveContainer width="100%" height="100%">
                            <PieChart>
                                <Pie data={severityData} cx="50%" cy="50%" innerRadius={65} outerRadius={90}
                                    dataKey="value" nameKey="name" paddingAngle={6} strokeWidth={0}>
                                    {severityData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                                </Pie>
                                <Tooltip contentStyle={{ background: 'rgba(255,255,255,0.9)', backdropFilter: 'blur(10px)', border: '1px solid rgba(255,255,255,1)', borderRadius: 16, color: '#1e293b', fontSize: 12, fontWeight: 'bold', boxShadow: '0 4px 20px rgba(0,0,0,0.05)' }} />
                            </PieChart>
                        </ResponsiveContainer>
                    </div>
                    <div className="flex flex-wrap gap-5 justify-center mt-4">
                        {severityData.map((d, i) => (
                            <div key={d.name} className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-widest text-slate-600">
                                <div className="w-2.5 h-2.5 rounded-full shadow-sm" style={{ background: COLORS[i % COLORS.length] }} />
                                {d.name} <span className="text-slate-400 ms-1">({d.value})</span>
                            </div>
                        ))}
                    </div>
                </div>
            </div>

            {/* Top detections */}
            {stats?.top_detection_types && (
                <div className="card-glass">
                    <div className="flex items-center justify-between mb-6">
                        <h3 className="text-xs font-bold text-slate-500 uppercase tracking-widest">{t('dashboard.top_detections')}</h3>
                        <div className="flex gap-1 p-1 bg-white/40 backdrop-blur-md border border-white/60 rounded-full shadow-sm w-fit">
                            {([['daily', t('dashboard.period_daily')], ['weekly', t('dashboard.period_weekly')], ['monthly', t('dashboard.period_monthly')]] as const).map(([p, label]) => (
                                <button key={p} onClick={() => setDetectionsPeriod(p)}
                                    className={`px-3 py-1.5 rounded-full text-[10px] font-bold uppercase tracking-widest transition-all duration-300 ${detectionsPeriod === p
                                        ? 'bg-white shadow-sm text-pink-600'
                                        : 'text-slate-500 hover:text-slate-800 hover:bg-white/60'
                                        }`}>
                                    {label}
                                </button>
                            ))}
                        </div>
                    </div>

                    {stats.top_detection_types.length > 0 ? (
                        <div className="space-y-4">
                            {stats.top_detection_types.map((d) => {
                                const max = stats.top_detection_types[0].count;
                                return (
                                    <div key={d.type} className="flex items-center gap-4">
                                        <span className="text-sm font-semibold text-slate-700 w-32 truncate">{d.type}</span>
                                        <div className="flex-1 h-2 bg-black/5 rounded-full overflow-hidden shadow-inner flex flex-row-reverse">
                                            <div className="h-full bg-gradient-to-l from-[#FF8D7B] to-[#FF6B9E] rounded-full transition-all duration-1000 ease-out" style={{ width: `${(d.count / max) * 100}%` }} />
                                        </div>
                                        <span className="text-sm font-bold text-slate-800 w-12 text-left">{d.count}</span>
                                    </div>
                                );
                            })}
                        </div>
                    ) : (
                        <div className="py-8 text-center text-slate-500 text-sm font-medium">
                            {t('dashboard.no_detections')}
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}
