import { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { MapContainer, TileLayer, Marker, Polyline, useMapEvents } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { X, CheckCircle2, MapPin, Eraser } from 'lucide-react';
import api from '@/services/api';

function WaypointSelector({ waypoints, setWaypoints }: { waypoints: [number, number][], setWaypoints: any }) {
    useMapEvents({
        click(e) {
            setWaypoints([...waypoints, [e.latlng.lat, e.latlng.lng]]);
        }
    });
    return null;
}

export default function CreateMissionModal({ onClose, onSuccess }: { onClose: () => void, onSuccess: () => void }) {
    const { t } = useTranslation();
    const [drones, setDrones] = useState<{ id: string; name: string }[]>([]);
    const [selectedDrone, setSelectedDrone] = useState('');
    const [waypoints, setWaypoints] = useState<[number, number][]>([]);
    const [scheduledStartTime, setScheduledStartTime] = useState('');
    const [endCondition, setEndCondition] = useState('rtb'); // Default to Return to Base
    const [notes, setNotes] = useState('');
    const [creating, setCreating] = useState(false);

    useEffect(() => {
        api.get('/drones').then(res => {
            setDrones(res.data);
            if (res.data.length > 0) setSelectedDrone(res.data[0].id);
        });
    }, []);

    const handleCreate = async () => {
        if (!selectedDrone || waypoints.length < 2) return;
        setCreating(true);
        try {
            const geojson = {
                type: 'LineString',
                coordinates: waypoints.map(wp => [wp[1], wp[0]])
            };
            await api.post('/missions', {
                drone_id: selectedDrone,
                scheduled_start_time: scheduledStartTime ? new Date(scheduledStartTime).toISOString() : null,
                end_condition: endCondition,
                notes,
                area_geojson: JSON.stringify(geojson)
            });
            onSuccess();
        } catch (err) {
            console.error(err);
        } finally {
            setCreating(false);
        }
    };

    const initialCenter: [number, number] = [25.276987, 55.296249];

    return (
        <div className="fixed inset-0 bg-slate-900/30 backdrop-blur-sm z-50 flex items-center justify-center p-4">
            <div className="bg-white/60 backdrop-blur-2xl border border-white/60 shadow-2xl rounded-2xl w-full max-w-4xl max-h-[90vh] flex flex-col animate-slide-up">
                <div className="flex items-start justify-between p-5 border-b border-slate-200/50">
                    <div>
                        <h2 className="text-[16px] font-semibold text-slate-800 tracking-tight">{t('missions.create')}</h2>
                        <p className="text-[12px] text-slate-500 mt-1">{t('missions.create_desc')}</p>
                    </div>
                    <button onClick={onClose} className="p-1 text-slate-400 hover:text-slate-600 transition-colors">
                        <X className="w-5 h-5" strokeWidth={1.5} />
                    </button>
                </div>

                <div className="flex-1 overflow-auto grid md:grid-cols-3">
                    <div className="p-5 border-b md:border-b-0 md:border-r border-slate-200/50 space-y-5">
                        <div>
                            <label className="block text-[11px] uppercase tracking-wider text-slate-500 mb-2">{t('missions.select_drone')}</label>
                            <select value={selectedDrone} onChange={e => setSelectedDrone(e.target.value)} className="input w-full bg-white/50 focus:bg-white text-slate-700">
                                {drones.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
                            </select>
                        </div>

                        <div>
                            <label className="block text-[11px] uppercase tracking-wider text-slate-500 mb-2">{t('missions.scheduled_start', 'Scheduled Start')}</label>
                            <input
                                type="datetime-local"
                                value={scheduledStartTime}
                                onChange={e => setScheduledStartTime(e.target.value)}
                                className="input w-full bg-white/50 focus:bg-white text-slate-700"
                            />
                        </div>

                        <div>
                            <label className="block text-[11px] uppercase tracking-wider text-slate-500 mb-2">{t('missions.end_condition', 'End Condition')}</label>
                            <select value={endCondition} onChange={e => setEndCondition(e.target.value)} className="input w-full bg-white/50 focus:bg-white text-slate-700">
                                <option value="rtb">{t('missions.condition_rtb', 'Return to Base')}</option>
                                <option value="hover">{t('missions.condition_hover', 'Hover')}</option>
                                <option value="land">{t('missions.condition_land', 'Land Immediately')}</option>
                            </select>
                        </div>

                        <div>
                            <label className="block text-[11px] uppercase tracking-wider text-slate-500 mb-2">{t('missions.notes')}</label>
                            <textarea value={notes} onChange={e => setNotes(e.target.value)} className="input w-full bg-white/50 focus:bg-white text-slate-700" rows={3} placeholder={t('missions.notes_placeholder')} />
                        </div>
                        <div className="p-4 bg-blue-50/50 border border-blue-100 rounded-xl">
                            <h3 className="text-[12px] font-medium text-blue-700 mb-1">{t('missions.route_info')}</h3>
                            <p className="text-[11px] text-blue-600/80 leading-relaxed">{t('missions.route_desc')}</p>
                            <div className="mt-4 text-[12px] text-blue-700 font-mono flex items-center gap-2">
                                <MapPin className="w-4 h-4" />
                                {waypoints.length} {t('missions.waypoints')}
                            </div>
                        </div>
                    </div>
                    <div className="md:col-span-2 relative min-h-[400px] z-0">
                        <MapContainer center={initialCenter} zoom={13} className="w-full h-full absolute inset-0">
                            <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                            <WaypointSelector waypoints={waypoints} setWaypoints={setWaypoints} />
                            {waypoints.map((pos, i) => (
                                <Marker key={i} position={pos} />
                            ))}
                            {waypoints.length > 1 && <Polyline positions={waypoints} color="#3b82f6" weight={3} dashArray="5, 8" />}
                        </MapContainer>
                        <button onClick={() => setWaypoints([])} disabled={waypoints.length === 0} className="absolute top-4 right-4 z-[400] btn-outline h-8 px-3 text-[10px] shadow-sm">
                            <Eraser className="w-3.5 h-3.5" />
                            {t('missions.clear_route')}
                        </button>
                    </div>
                </div>

                <div className="p-4 border-t border-slate-200/50 flex justify-end gap-3">
                    <button onClick={onClose} className="btn-outline text-[12px] h-10 px-5">{t('missions.common_cancel')}</button>
                    <button onClick={handleCreate} disabled={creating || waypoints.length < 2 || !selectedDrone} className="btn-primary text-[12px] h-10 px-5 transition-all">
                        <CheckCircle2 className="w-4 h-4 me-1.5" />
                        {creating ? t('missions.common_saving') : t('missions.save_mission')}
                    </button>
                </div>
            </div>
        </div>
    );
}
