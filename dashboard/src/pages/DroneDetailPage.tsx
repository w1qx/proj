import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useDroneStore } from '@/store/droneStore';
import { statusColor, formatDateTime } from '@/utils/format';
import { ArrowLeft, Radio, Radar, Cpu, MapPin, Calendar, Hash } from 'lucide-react';

export default function DroneDetailPage() {
    const { id } = useParams<{ id: string }>();
    const { selected, fetchDrone } = useDroneStore();
    const navigate = useNavigate();
    const [loading, setLoading] = useState(true);

    useEffect(() => { if (id) fetchDrone(id).finally(() => setLoading(false)); }, [id]);

    if (loading) return <div className="text-center py-16 text-gray-600 text-[13px]">Loading...</div>;
    if (!selected) return <div className="text-center py-16 text-gray-600 text-[13px]">Drone not found</div>;

    const d = selected;
    const fields = [
        { icon: Hash, label: 'Status', value: d.status },
        { icon: Cpu, label: 'Model', value: d.model || '—' },
        { icon: MapPin, label: 'Facility', value: d.facility_id || '—' },
        { icon: Calendar, label: 'Registered', value: formatDateTime(d.created_at) },
    ];

    return (
        <div className="space-y-6 animate-fade-in">
            <button onClick={() => navigate('/drones')} className="btn-ghost text-[11px] -ml-2">
                <ArrowLeft className="w-3.5 h-3.5" strokeWidth={1.5} /> Back to Fleet
            </button>

            <div className="card">
                <div className="flex items-center justify-between mb-6">
                    <div className="flex items-center gap-4">
                        <div className="w-12 h-12 rounded-2xl bg-blue-500/10 border border-blue-500/10 flex items-center justify-center">
                            <Radar className="w-6 h-6 text-blue-400" strokeWidth={1.5} />
                        </div>
                        <div>
                            <h1 className="text-[18px] font-semibold text-white tracking-tight">{d.name}</h1>
                            <p className="text-[12px] text-gray-600 font-mono">{d.serial_number}</p>
                        </div>
                    </div>
                    <span className={`${statusColor(d.status)} text-[11px]`}>{d.status}</span>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    {fields.map(({ icon: Icon, label, value }) => (
                        <div key={label} className="bg-white/[0.02] rounded-lg p-4 border border-white/[0.03]">
                            <div className="flex items-center gap-1.5 mb-1.5">
                                <Icon className="w-3 h-3 text-gray-600" strokeWidth={1.5} />
                                <span className="text-[9px] text-gray-600 uppercase tracking-wider">{label}</span>
                            </div>
                            <div className="text-[13px] font-medium text-white capitalize">{value}</div>
                        </div>
                    ))}
                </div>
            </div>

            <button onClick={() => navigate('/monitor', { state: { droneId: d.id } })} className="btn-primary">
                <Radio className="w-4 h-4" strokeWidth={1.5} /> Open Live Monitor
            </button>
        </div>
    );
}
