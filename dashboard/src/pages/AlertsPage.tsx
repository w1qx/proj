import { useEffect, useState } from 'react';
import { useAlertStore } from '@/store/alertStore';
import { useTranslation } from 'react-i18next';
import { severityColor, formatDateTime, timeAgo } from '@/utils/format';
import type { Alert, Severity } from '@/types/api';
import { X, CheckCircle2, Clock, Image, AlertTriangle, Filter } from 'lucide-react';

function AlertDetailModal({ alert, onClose }: { alert: Alert; onClose: () => void }) {
    const { t } = useTranslation();
    const { acknowledgeAlert } = useAlertStore();
    const [notes, setNotes] = useState('');
    const [acking, setAcking] = useState(false);

    const handleAck = async () => { setAcking(true); await acknowledgeAlert(alert.id, notes); setAcking(false); onClose(); };

    return (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4" onClick={onClose}>
            <div className="bg-[#111621] border border-white/[0.06] rounded-2xl w-full max-w-lg p-0 animate-slide-up" onClick={(e) => e.stopPropagation()}>
                {/* Header */}
                <div className="flex items-start justify-between p-5 pb-4 border-b border-white/[0.04]">
                    <div>
                        <span className={severityColor(alert.severity)}>{alert.severity}</span>
                        <h2 className="text-[15px] font-semibold text-slate-800 mt-2 tracking-tight">{alert.title}</h2>
                    </div>
                    <button onClick={onClose} className="p-1 rounded-md text-gray-600 hover:text-gray-300 hover:bg-white/[0.04] transition-all">
                        <X className="w-4 h-4" strokeWidth={1.5} />
                    </button>
                </div>

                <div className="p-5 space-y-4">
                    {/* Meta */}
                    <div className="grid grid-cols-2 gap-3">
                        {[
                            { label: t('alerts.lbl_rule'), value: alert.rule_type },
                            { label: t('alerts.lbl_time'), value: formatDateTime(alert.created_at) },
                            { label: t('alerts.lbl_drone'), value: alert.drone_id.slice(0, 8) + '...' },
                            { label: t('alerts.lbl_mission'), value: alert.mission_id?.slice(0, 8) || '—' },
                        ].map((item) => (
                            <div key={item.label} className="bg-white/[0.02] rounded-lg p-3">
                                <div className="text-[9px] text-gray-600 uppercase tracking-wider">{item.label}</div>
                                <div className="text-[12px] text-gray-300 mt-0.5 font-mono">{item.value as React.ReactNode}</div>
                            </div>
                        ))}
                    </div>

                    {typeof alert.description === 'string' && <p className="text-[12px] text-gray-400 leading-relaxed">{alert.description}</p>}

                    {alert.evidence?.image_url && (
                        <div className="rounded-xl overflow-hidden bg-white/[0.02] border border-white/[0.04]">
                            <img src={alert.evidence.image_url as string} alt="Evidence" className="w-full max-h-48 object-cover" />
                            <div className="px-3 py-2 flex items-center gap-1.5 text-[10px] text-gray-500">
                                <Image className="w-3 h-3" strokeWidth={1.5} /> {t('alerts.evidence_snapshot')}
                            </div>
                        </div>
                    )}

                    {!alert.acknowledged && (
                        <div className="space-y-3 pt-3 border-t border-white/[0.04]">
                            <textarea value={notes} onChange={(e) => setNotes(e.target.value)}
                                className="input" rows={2} placeholder={t('alerts.ack_notes_placeholder')} />
                            <button onClick={handleAck} disabled={acking} className="btn-primary w-full h-10">
                                <CheckCircle2 className="w-3.5 h-3.5" strokeWidth={1.5} />
                                {acking ? t('alerts.acking') : t('alerts.ack_button')}
                            </button>
                        </div>
                    )}
                    {alert.acknowledged && (
                        <div className="flex items-center gap-2 bg-emerald-500/[0.06] border border-emerald-500/10 rounded-lg p-3">
                            <CheckCircle2 className="w-4 h-4 text-emerald-500" strokeWidth={1.5} />
                            <span className="text-[12px] text-emerald-400">{t('alerts.acknowledged_status')} {alert.acknowledged_at && `— ${timeAgo(alert.acknowledged_at)}`}</span>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

export default function AlertsPage() {
    const { t } = useTranslation();
    const { alerts, total, pages, filters, isLoading, fetchAlerts, setFilters } = useAlertStore();
    const [selected, setSelected] = useState<Alert | null>(null);

    useEffect(() => { fetchAlerts(); }, [filters]);

    const severities: Severity[] = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'OPERATIONAL'];

    return (
        <div className="space-y-4 animate-fade-in">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-[18px] font-semibold text-slate-800 tracking-tight">{t('alerts.title')}</h1>
                    <p className="text-[12px] text-gray-600 mt-0.5">{t('alerts.total', { total })}</p>
                </div>
                <div className="flex items-center gap-1.5 text-gray-600">
                    <Filter className="w-3.5 h-3.5" strokeWidth={1.5} />
                    <span className="text-[11px]">{t('alerts.filter')}</span>
                </div>
            </div>

            {/* Severity filter chips */}
            <div className="flex flex-wrap gap-1.5">
                <button onClick={() => setFilters({ severity: undefined })}
                    className={`px-3 py-1.5 rounded-lg text-[11px] font-medium transition-all ${!filters.severity ? 'bg-blue-600/15 text-blue-400 ring-1 ring-blue-500/20' : 'bg-white/[0.02] text-gray-600 hover:text-gray-400'}`}>
                    {t('alerts.filter_all')}
                </button>
                {severities.map((s) => (
                    <button key={s} onClick={() => setFilters({ severity: s })}
                        className={`px-3 py-1.5 rounded-lg text-[11px] font-medium transition-all ${filters.severity === s ? 'bg-blue-600/15 text-blue-400 ring-1 ring-blue-500/20' : 'bg-white/[0.02] text-gray-600 hover:text-gray-400'}`}>
                        {s}
                    </button>
                ))}
                <div className="flex-1" />
                <button onClick={() => setFilters({ acknowledged: filters.acknowledged === false ? undefined : false })}
                    className={`px-3 py-1.5 rounded-lg text-[11px] font-medium transition-all ${filters.acknowledged === false ? 'bg-red-500/10 text-red-400 ring-1 ring-red-500/20' : 'bg-white/[0.02] text-gray-600 hover:text-gray-400'}`}>
                    {t('alerts.filter_unacked')}
                </button>
            </div>

            {/* Table */}
            <div className="card p-0 overflow-hidden">
                <table className="w-full">
                    <thead>
                        <tr className="border-b border-white/[0.04]">
                            {[t('alerts.th_severity'), t('alerts.th_alert'), t('alerts.th_rule'), t('alerts.th_time'), t('alerts.th_status')].map((h, i) => (
                                <th key={i} className="text-start px-4 py-3 table-header">{h}</th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {isLoading ? (
                            <tr><td colSpan={5} className="px-4 py-12 text-center text-gray-600 text-[13px]">{t('alerts.loading')}</td></tr>
                        ) : alerts.length === 0 ? (
                            <tr><td colSpan={5} className="px-4 py-12 text-center">
                                <AlertTriangle className="w-5 h-5 text-gray-700 mx-auto mb-2" strokeWidth={1.5} />
                                <p className="text-[13px] text-gray-600">{t('alerts.not_found')}</p>
                            </td></tr>
                        ) : alerts.map((a) => (
                            <tr key={a.id} onClick={() => setSelected(a)}
                                className="border-b border-white/[0.02] hover:bg-white/[0.015] cursor-pointer transition-colors">
                                <td className="px-4 py-3"><span className={severityColor(a.severity)}>{a.severity}</span></td>
                                <td className="px-4 py-3 text-[13px] text-gray-300">{a.title}</td>
                                <td className="px-4 py-3 text-[12px] text-gray-500 font-mono">{a.rule_type}</td>
                                <td className="px-4 py-3">
                                    <div className="flex items-center gap-1.5 text-[11px] text-gray-600">
                                        <Clock className="w-3 h-3" strokeWidth={1.5} />
                                        {timeAgo(a.created_at)}
                                    </div>
                                </td>
                                <td className="px-4 py-3">
                                    {a.acknowledged
                                        ? <span className="badge-low"><CheckCircle2 className="w-3 h-3" strokeWidth={1.5} /> {t('alerts.status_acked')}</span>
                                        : <span className="badge-critical">{t('alerts.status_open')}</span>
                                    }
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>

            {/* Pagination */}
            {pages > 1 && (
                <div className="flex items-center justify-center gap-3">
                    <button onClick={() => setFilters({ page: Math.max(1, filters.page - 1) })}
                        disabled={filters.page <= 1} className="btn-ghost text-[11px]">{t('alerts.prev')}</button>
                    <span className="text-[11px] text-gray-600">{filters.page} / {pages}</span>
                    <button onClick={() => setFilters({ page: Math.min(pages, filters.page + 1) })}
                        disabled={filters.page >= pages} className="btn-ghost text-[11px]">{t('alerts.next')}</button>
                </div>
            )}

            {selected && <AlertDetailModal alert={selected} onClose={() => setSelected(null)} />}
        </div>
    );
}
