import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useDroneStore } from '@/store/droneStore';
import { useTranslation } from 'react-i18next';
import { statusColor, formatDateTime } from '@/utils/format';
import { ArrowLeft, ArrowRight, Radio, Radar, Cpu, MapPin, Calendar, Hash } from 'lucide-react';

export default function DroneDetailPage() {
    const { id } = useParams<{ id: string }>();
    const { t, i18n } = useTranslation();
    const { selected, fetchDrone } = useDroneStore();
    const navigate = useNavigate();
    const [loading, setLoading] = useState(true);

    const isRtl = i18n.language.startsWith('ar');
    const BackArrow = isRtl ? ArrowRight : ArrowLeft;

    useEffect(() => { if (id) fetchDrone(id).finally(() => setLoading(false)); }, [id]);

    if (loading) return <div className="text-center py-16 text-gray-600 text-[13px]">{t('drone_detail.loading')}</div>;
    if (!selected) return <div className="text-center py-16 text-gray-600 text-[13px]">{t('drone_detail.not_found')}</div>;

    const d = selected;
    const fields = [
        { icon: Hash, label: t('drone_detail.lbl_status'), value: d.status },
        { icon: Cpu, label: t('drone_detail.lbl_model'), value: d.model || '—' },
        { icon: MapPin, label: t('drone_detail.lbl_facility'), value: d.facility_id || '—' },
        { icon: Calendar, label: t('drone_detail.lbl_registered'), value: formatDateTime(d.created_at) },
    ];

    return (
        <div className="space-y-6 animate-fade-in">
            <button onClick={() => navigate('/drones')} className="btn btn-ghost text-[11px] font-bold text-slate-400 hover:text-slate-800 -ms-2">
                <BackArrow className="w-3.5 h-3.5" strokeWidth={2} /> {t('drone_detail.back_fleet')}
            </button>

            <div className="card-glass">
                <div className="flex flex-col md:flex-row md:items-center justify-between mb-8 gap-4">
                    <div className="flex items-center gap-5">
                        <div className="w-14 h-14 rounded-2xl bg-blue-100 border border-blue-200 shadow-sm flex items-center justify-center">
                            <Radar className="w-7 h-7 text-blue-500" strokeWidth={2} />
                        </div>
                        <div>
                            <h1 className="text-[18px] font-bold text-slate-800 tracking-tight">{d.name}</h1>
                            <p className="text-[12px] text-slate-500 font-mono font-bold uppercase tracking-widest mt-1">{d.serial_number}</p>
                        </div>
                    </div>
                    <span className={`${statusColor(d.status)} text-[11px] self-start md:self-auto`}>{d.status}</span>
                </div>

                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                    {fields.map(({ icon: Icon, label, value }) => (
                        <div key={label} className="bg-white/50 backdrop-blur-md rounded-2xl p-5 border border-white/60 shadow-sm transition-all hover:bg-white/80">
                            <div className="flex items-center gap-2 mb-2">
                                <Icon className="w-4 h-4 text-slate-400" strokeWidth={2} />
                                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">{label}</span>
                            </div>
                            <div className="text-[13px] font-bold text-slate-800 capitalize mt-1 truncate">{value}</div>
                        </div>
                    ))}
                </div>
            </div>

            <button onClick={() => navigate('/monitor', { state: { droneId: d.id } })} className="btn btn-primary w-full sm:w-auto shadow-xl hover:shadow-emerald-500/40">
                <Radio className="w-4 h-4" strokeWidth={2.5} /> {t('drone_detail.open_monitor')}
            </button>
        </div>
    );
}
