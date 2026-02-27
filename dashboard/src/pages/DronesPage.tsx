import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDroneStore } from '@/store/droneStore';
import { useTranslation } from 'react-i18next';
import { statusColor, timeAgo } from '@/utils/format';
import { Radar, ChevronLeft, ChevronRight, MapPin, Cpu, Clock } from 'lucide-react';

export default function DronesPage() {
    const { t, i18n } = useTranslation();
    const { drones, isLoading, fetchDrones } = useDroneStore();
    const navigate = useNavigate();

    const isRtl = i18n.language.startsWith('ar');
    const ChevronIcon = isRtl ? ChevronLeft : ChevronRight;

    useEffect(() => { fetchDrones(); }, []);

    return (
        <div className="space-y-6 animate-fade-in">
            <div>
                <h1 className="text-[18px] font-semibold text-slate-800 tracking-tight">{t('drones.title')}</h1>
                <p className="text-[12px] text-gray-600 mt-0.5">{t('drones.registered_drones', { count: drones.length })}</p>
            </div>

            {isLoading ? (
                <div className="text-center py-16 text-gray-600 text-[13px]">{t('drones.loading')}</div>
            ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                    {drones.map((d) => (
                        <div key={d.id} className="card group hover:border-white/[0.08] transition-all duration-200 cursor-pointer"
                            onClick={() => navigate(`/drones/${d.id}`)}>
                            <div className="flex items-start justify-between mb-4">
                                <div className="flex items-center gap-3">
                                    <div className="w-10 h-10 rounded-xl bg-white/[0.03] border border-white/[0.04] flex items-center justify-center group-hover:border-blue-500/20 transition-colors">
                                        <Radar className="w-5 h-5 text-gray-600 group-hover:text-blue-400 transition-colors" strokeWidth={1.5} />
                                    </div>
                                    <div>
                                        <h3 className="text-[13px] font-semibold text-slate-800 tracking-tight">{d.name}</h3>
                                        <p className="text-[10px] text-gray-600 font-mono tracking-wide">{d.serial_number}</p>
                                    </div>
                                </div>
                                <span className={statusColor(d.status)}>{d.status}</span>
                            </div>

                            <div className="space-y-2 text-[11px]">
                                {d.facility_id && (
                                    <div className="flex items-center gap-2 text-gray-500">
                                        <MapPin className="w-3 h-3 text-gray-700" strokeWidth={1.5} />
                                        <span>{d.facility_id}</span>
                                    </div>
                                )}
                                {d.model && (
                                    <div className="flex items-center gap-2 text-gray-500">
                                        <Cpu className="w-3 h-3 text-gray-700" strokeWidth={1.5} />
                                        <span>{d.model}</span>
                                    </div>
                                )}
                                <div className="flex items-center gap-2 text-gray-600">
                                    <Clock className="w-3 h-3 text-gray-700" strokeWidth={1.5} />
                                    <span>{timeAgo(d.created_at)}</span>
                                </div>
                            </div>

                            <div className="mt-4 pt-3 border-t border-white/[0.04] flex justify-between items-center">
                                <span className="text-[11px] text-blue-500/70 group-hover:text-blue-400 transition-colors">{t('drones.view_details')}</span>
                                <ChevronIcon className="w-3.5 h-3.5 text-gray-700 group-hover:text-blue-400 transition-colors" strokeWidth={1.5} />
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
