import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import { alertWS } from '@/services/websocket';
import { useAlertStore } from '@/store/alertStore';
import { useAuthStore } from '@/store/authStore';
import api from '@/services/api';
import { severityColor, timeAgo } from '@/utils/format';
import { Battery, Gauge, Compass, Mountain, MapPin, Radio, Wifi, WifiOff, Video } from 'lucide-react';

const droneIcon = L.divIcon({
    html: `<div style="width:32px;height:32px;display:flex;align-items:center;justify-content:center;">
    <div style="width:12px;height:12px;background:#3b82f6;border-radius:50%;box-shadow:0 0 12px 4px rgba(59,130,246,.4);"></div>
  </div>`,
    iconSize: [32, 32], iconAnchor: [16, 16], className: '',
});

function Widget({ label, value, icon: Icon, accent }: { label: string; value: string; icon: any; accent?: string }) {
    return (
        <div className="bg-white/[0.02] border border-white/[0.03] rounded-lg px-3 py-2.5 flex items-center gap-2.5">
            <Icon className={`w-4 h-4 ${accent || 'text-gray-600'}`} strokeWidth={1.5} />
            <div>
                <div className="text-[9px] text-gray-600 uppercase tracking-wider">{label}</div>
                <div className="text-[13px] font-semibold text-slate-800 font-mono tracking-tight">{value}</div>
            </div>
        </div>
    );
}

function MapFollower({ position }: { position: [number, number] }) {
    const map = useMap();
    useEffect(() => { map.setView(position, map.getZoom()); }, [position]);
    return null;
}

export default function LiveMonitorPage() {
    const { t } = useTranslation();
    const liveAlerts = useAlertStore((s) => s.liveAlerts);
    const [wsStatus, setWsStatus] = useState(alertWS.status);
    const [telemetry, setTelemetry] = useState({
        lat: 25.276987, lon: 55.296249, alt: 120, battery: 85, speed: 12.5, heading: 45,
    });

    const [drones, setDrones] = useState<{ id: string; name: string }[]>([]);
    const [selectedDrone, setSelectedDrone] = useState<string>('');
    const [videoFrame, setVideoFrame] = useState<string | null>(null);
    const token = useAuthStore((s) => s.token);

    // Fetch drones
    useEffect(() => {
        api.get('/drones').then(res => {
            setDrones(res.data);
            if (res.data.length > 0) setSelectedDrone(res.data[0].id);
        }).catch(err => console.error("Failed to load drones", err));
    }, []);

    // Video WebSocket
    useEffect(() => {
        if (!selectedDrone || !token) return;
        setVideoFrame(null);

        const wsUrl = `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws/video?role=viewer&drone_id=${selectedDrone}&token=${token}`;
        const ws = new WebSocket(wsUrl);

        ws.onmessage = (e) => {
            if (e.data === 'pong') return;
            setVideoFrame(e.data);
        };

        const interval = setInterval(() => {
            if (ws.readyState === WebSocket.OPEN) ws.send('ping');
        }, 10000);

        return () => {
            clearInterval(interval);
            ws.close();
        };
    }, [selectedDrone, token]);

    useEffect(() => {
        alertWS.onStatusChange = setWsStatus;
        alertWS.connect();
        const timer = setInterval(() => {
            setTelemetry((t) => ({
                ...t,
                lat: t.lat + (Math.random() - 0.5) * 0.0005,
                lon: t.lon + (Math.random() - 0.5) * 0.0005,
                alt: Math.max(50, t.alt + (Math.random() - 0.5) * 5),
                battery: Math.max(0, t.battery - 0.02),
                speed: Math.max(0, t.speed + (Math.random() - 0.5) * 2),
                heading: (t.heading + (Math.random() - 0.5) * 10 + 360) % 360,
            }));
        }, 2000);
        return () => { clearInterval(timer); alertWS.disconnect(); };
    }, []);

    const position: [number, number] = [telemetry.lat, telemetry.lon];
    const WsIcon = wsStatus === 'connected' ? Wifi : WifiOff;

    return (
        <div className="space-y-3 animate-fade-in">
            <div className="flex items-center justify-between">
                <div>
                    <div className="flex items-center gap-3">
                        <h1 className="text-[18px] font-semibold text-slate-800 tracking-tight">{t('monitor.title')}</h1>
                        <select
                            value={selectedDrone}
                            onChange={(e) => setSelectedDrone(e.target.value)}
                            className="bg-white/40 border border-white/60 shadow-sm backdrop-blur-md text-[11px] font-medium text-slate-700 rounded-lg px-2 py-1 outline-none cursor-pointer hover:bg-white/50 transition-colors"
                        >
                            <option value="">{t('monitor.select_drone')}</option>
                            {drones.map(d => (
                                <option key={d.id} value={d.id}>{d.name}</option>
                            ))}
                        </select>
                    </div>
                    <p className="text-[12px] text-gray-600 mt-0.5">{t('monitor.subtitle')}</p>
                </div>
                <div className="flex items-center gap-2 bg-white/[0.02] border border-white/[0.04] rounded-lg px-3 py-1.5">
                    <div className={`w-1.5 h-1.5 rounded-full ${wsStatus === 'connected' ? 'bg-emerald-400 animate-pulse-dot' : wsStatus === 'connecting' ? 'bg-amber-400 animate-pulse' : 'bg-red-400'}`} />
                    <WsIcon className="w-3 h-3 text-gray-600" strokeWidth={1.5} />
                    <span className="text-[10px] text-gray-500 capitalize">{wsStatus === 'connected' ? t('monitor.status_connected') : wsStatus === 'connecting' ? t('monitor.status_connecting') : t('monitor.status_disconnected')}</span>
                </div>
            </div>

            {/* Split view */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-3" style={{ height: 'calc(100vh - 210px)' }}>
                {/* Video */}
                <div className="lg:col-span-1 card p-0 flex flex-col overflow-hidden">
                    <div className="px-4 py-3 border-b border-white/[0.04] flex items-center gap-2">
                        <Video className="w-3.5 h-3.5 text-gray-600" strokeWidth={1.5} />
                        <span className="text-[11px] font-medium text-gray-500 uppercase tracking-wider">{t('monitor.video_feed')}</span>
                    </div>
                    <div className="flex-1 bg-black/[0.03] shadow-inner flex items-center justify-center relative">
                        {videoFrame ? (
                            <img src={videoFrame} alt="Live feed" className="absolute inset-0 w-full h-full object-contain" />
                        ) : (
                            <div className="text-center">
                                <div className="w-12 h-12 rounded-full bg-white/40 border border-white/60 shadow-sm flex items-center justify-center mx-auto mb-3">
                                    <Radio className="w-5 h-5 text-gray-400" strokeWidth={1.5} />
                                </div>
                                <p className="text-[12px] text-gray-500 font-medium">{t('monitor.waiting_stream')}</p>
                                <p className="text-[10px] text-gray-400 mt-1">{t('monitor.select_connect')}</p>
                            </div>
                        )}
                    </div>
                </div>

                {/* Map */}
                <div className="lg:col-span-2 card p-0 flex flex-col overflow-hidden">
                    <div className="px-4 py-3 border-b border-white/[0.04] flex items-center justify-between">
                        <div className="flex items-center gap-2">
                            <MapPin className="w-3.5 h-3.5 text-gray-600" strokeWidth={1.5} />
                            <span className="text-[11px] font-medium text-gray-500 uppercase tracking-wider">{t('monitor.location')}</span>
                        </div>
                        <span className="text-[10px] text-gray-600 font-mono">{telemetry.lat.toFixed(6)}, {telemetry.lon.toFixed(6)}</span>
                    </div>
                    <div className="flex-1 relative" style={{ minHeight: 300 }}>
                        <MapContainer center={position} zoom={16} className="w-full h-full z-0" zoomControl={false}>
                            <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                            <Marker position={position} icon={droneIcon}>
                                <Popup><div className="text-[11px]"><strong>{t('monitor.active_drone')}</strong><br />{t('monitor.altitude')}: {telemetry.alt.toFixed(0)}m</div></Popup>
                            </Marker>
                            <MapFollower position={position} />
                        </MapContainer>
                    </div>
                </div>
            </div>

            {/* Telemetry */}
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
                <Widget icon={Battery} label={t('monitor.battery')} value={`${telemetry.battery.toFixed(0)}%`} accent={telemetry.battery < 25 ? 'text-red-400' : 'text-emerald-400'} />
                <Widget icon={Mountain} label={t('monitor.altitude')} value={`${telemetry.alt.toFixed(0)} m`} accent="text-blue-400" />
                <Widget icon={Gauge} label={t('monitor.speed')} value={`${telemetry.speed.toFixed(1)} m/s`} accent="text-cyan-400" />
                <Widget icon={Compass} label={t('monitor.heading')} value={`${telemetry.heading.toFixed(0)}°`} accent="text-purple-400" />
                <Widget icon={MapPin} label={t('monitor.latitude')} value={telemetry.lat.toFixed(6)} />
                <Widget icon={MapPin} label={t('monitor.longitude')} value={telemetry.lon.toFixed(6)} />
            </div>

            {/* Live alerts */}
            {liveAlerts.length > 0 && (
                <div className="card-glass">
                    <h3 className="text-[11px] font-medium text-gray-500 uppercase tracking-wider mb-3">{t('monitor.live_feed')}</h3>
                    <div className="space-y-2 max-h-36 overflow-y-auto">
                        {liveAlerts.slice(0, 10).map((a) => (
                            <div key={a.alert_id} className="flex items-center gap-3 text-[12px] animate-slide-right">
                                <span className={severityColor(a.severity)}>{a.severity}</span>
                                <span className="text-gray-300 flex-1 truncate">{a.title}</span>
                                <span className="text-[10px] text-gray-600 font-mono">{timeAgo(a.timestamp)}</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
