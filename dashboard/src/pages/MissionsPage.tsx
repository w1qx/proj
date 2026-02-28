import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '@/services/api';
import type { Mission } from '@/types/api';
import { useTranslation } from 'react-i18next';
import { formatDateTime } from '@/utils/format';
import { Target, ChevronLeft, ChevronRight, Clock, Circle, Plus, Trash2 } from 'lucide-react';
import { useAuthStore } from '@/store/authStore';
import CreateMissionModal from '@/components/missions/CreateMissionModal';

const statusBadge = (s: string) => s === 'active' ? 'badge-online' : s === 'completed' ? 'badge-operational' : s === 'pending' ? 'badge-low' : 'badge-offline';

export default function MissionsPage() {
    const { t, i18n } = useTranslation();
    const [missions, setMissions] = useState<Mission[]>([]);
    const [loading, setLoading] = useState(true);
    const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
    const navigate = useNavigate();
    const isAdmin = useAuthStore((s) => s.user?.role === 'admin');

    const isRtl = i18n.language.startsWith('ar');
    const ChevronIcon = isRtl ? ChevronLeft : ChevronRight;

    const fetchMissions = () => {
        setLoading(true);
        api.get('/missions').then((r) => setMissions(r.data?.items || r.data || []))
            .catch(() => { }).finally(() => setLoading(false));
    };

    const handleDelete = async (e: React.MouseEvent, missionId: string) => {
        e.stopPropagation();
        if (window.confirm(t('missions.confirm_delete') || 'Are you sure you want to delete this mission?')) {
            try {
                await api.delete(`/missions/${missionId}`);
                fetchMissions();
            } catch (err) {
                console.error("Failed to delete mission", err);
            }
        }
    };

    useEffect(() => {
        fetchMissions();
    }, []);

    return (
        <div className="space-y-4 animate-fade-in">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-[18px] font-semibold text-slate-800 tracking-tight">{t('missions.title')}</h1>
                    <p className="text-[12px] text-gray-600 mt-0.5">{t('missions.count', { count: missions.length })}</p>
                </div>
                {isAdmin && (
                    <button onClick={() => setIsCreateModalOpen(true)} className="btn-primary flex items-center gap-1.5 h-9 px-4 shadow-xl">
                        <Plus className="w-4 h-4" />
                        <span className="text-[12px] font-medium">{t('missions.create_mission')}</span>
                    </button>
                )}
            </div>

            <div className="card p-0 overflow-hidden">
                <table className="w-full">
                    <thead>
                        <tr className="border-b border-white/[0.04]">
                            {[t('missions.th_mission'), t('missions.th_status'), t('missions.th_started'), t('missions.th_duration'), ''].map((h, i) => (
                                <th key={i} className="text-start px-4 py-3 table-header">{h}</th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {loading ? (
                            <tr><td colSpan={5} className="px-4 py-12 text-center text-gray-600 text-[13px]">{t('missions.loading')}</td></tr>
                        ) : missions.length === 0 ? (
                            <tr><td colSpan={5} className="px-4 py-12 text-center">
                                <Target className="w-5 h-5 text-gray-700 mx-auto mb-2" strokeWidth={1.5} />
                                <p className="text-[13px] text-gray-600">{t('missions.not_found')}</p>
                            </td></tr>
                        ) : missions.map((m) => (
                            <tr key={m.id} className="border-b border-white/[0.02] hover:bg-white/[0.015] cursor-pointer transition-colors"
                                onClick={() => navigate(`/missions/${m.id}`)}>
                                <td className="px-4 py-3">
                                    <div className="flex items-center gap-3">
                                        <div className="w-8 h-8 rounded-lg bg-white/[0.03] border border-white/[0.04] flex items-center justify-center">
                                            <Target className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                                        </div>
                                        <div>
                                            <div className="text-[12px] font-medium text-gray-300 font-mono">{m.id.slice(0, 8)}</div>
                                            <div className="text-[10px] text-gray-600">{t('missions.drone_id', { id: m.drone_id.slice(0, 6) })}</div>
                                        </div>
                                    </div>
                                </td>
                                <td className="px-4 py-3"><span className={statusBadge(m.status)}>{m.status}</span></td>
                                <td className="px-4 py-3">
                                    <div className="flex items-center gap-1.5 text-[11px] text-gray-500">
                                        <Clock className="w-3 h-3 text-gray-700" strokeWidth={1.5} />
                                        {formatDateTime(m.started_at)}
                                    </div>
                                </td>
                                <td className="px-4 py-3 text-[12px]">
                                    {m.status === 'active'
                                        ? <span className="flex items-center gap-1.5 text-emerald-400"><Circle className="w-2 h-2 fill-emerald-400" /> {t('missions.status_active')}</span>
                                        : m.status === 'completed'
                                            ? <span className="text-gray-600">{t('missions.status_completed')}</span>
                                            : <span className="text-gray-600">{t('missions.status_pending')}</span>
                                    }
                                </td>
                                <td className="px-4 py-3">
                                    <div className="flex items-center gap-2">
                                        {isAdmin && (
                                            <button
                                                onClick={(e) => handleDelete(e, m.id)}
                                                className="p-1.5 text-gray-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                                                title={t('missions.delete_mission')}
                                            >
                                                <Trash2 className="w-4 h-4" strokeWidth={1.5} />
                                            </button>
                                        )}
                                        <ChevronIcon className="w-4 h-4 text-gray-700" strokeWidth={1.5} />
                                    </div>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>

            {isCreateModalOpen && (
                <CreateMissionModal
                    onClose={() => setIsCreateModalOpen(false)}
                    onSuccess={() => {
                        setIsCreateModalOpen(false);
                        fetchMissions();
                    }}
                />
            )}
        </div>
    );
}
