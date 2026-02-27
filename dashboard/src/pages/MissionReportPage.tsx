import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import api from '@/services/api';
import type { MissionReport } from '@/types/api';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { jsPDF } from 'jspdf';
import { ArrowLeft, FileDown, Crosshair, Activity, Clock, Battery, Zap } from 'lucide-react';

export default function MissionReportPage() {
    const { id } = useParams<{ id: string }>();
    const [report, setReport] = useState<MissionReport | null>(null);
    const [loading, setLoading] = useState(true);
    const navigate = useNavigate();

    useEffect(() => {
        if (id) api.get<MissionReport>(`/missions/${id}/report`).then((r) => setReport(r.data))
            .catch(() => { }).finally(() => setLoading(false));
    }, [id]);

    const exportPDF = () => {
        if (!report) return;
        const doc = new jsPDF();
        doc.setFontSize(16); doc.text('Mission Report', 20, 25);
        doc.setFontSize(10);
        doc.text(`Mission: ${report.mission_id}`, 20, 40);
        doc.text(`Status: ${report.status}`, 20, 48);
        doc.text(`Duration: ${report.duration_seconds ? `${(report.duration_seconds / 60).toFixed(1)} min` : 'N/A'}`, 20, 56);
        doc.text(`Detections: ${report.total_detections}`, 20, 64);
        doc.text(`Battery: ${report.battery_start ?? '—'}% → ${report.battery_end ?? '—'}%`, 20, 72);
        let y = 86; doc.setFontSize(12); doc.text('Alerts by Severity', 20, y); y += 10; doc.setFontSize(9);
        Object.entries(report.events_by_severity).forEach(([s, c]) => { doc.text(`  ${s}: ${c}`, 20, y); y += 7; });
        doc.save(`mission_${report.mission_id.slice(0, 8)}.pdf`);
    };

    if (loading) return <div className="text-center py-16 text-gray-600 text-[13px]">Loading report...</div>;
    if (!report) return <div className="text-center py-16 text-gray-600 text-[13px]">Report not found</div>;

    const severityData = Object.entries(report.events_by_severity).map(([name, value]) => ({ name, value }));
    const stats = [
        { icon: Crosshair, label: 'Detections', value: report.total_detections },
        { icon: Activity, label: 'Telemetry', value: report.telemetry_count },
        { icon: Clock, label: 'Duration', value: report.duration_seconds ? `${(report.duration_seconds / 60).toFixed(0)}m` : '—' },
        { icon: Zap, label: 'Battery Used', value: report.battery_usage ? `${report.battery_usage}%` : '—' },
    ];

    return (
        <div className="space-y-6 animate-fade-in">
            <div className="flex items-center justify-between">
                <div>
                    <button onClick={() => navigate('/missions')} className="btn-ghost text-[11px] -ml-2 mb-2">
                        <ArrowLeft className="w-3.5 h-3.5" strokeWidth={1.5} /> Back
                    </button>
                    <h1 className="text-[18px] font-semibold text-slate-800 tracking-tight">Mission Report</h1>
                    <p className="text-[11px] text-gray-600 font-mono mt-0.5">{report.mission_id.slice(0, 12)}</p>
                </div>
                <button onClick={exportPDF} className="btn-primary text-[12px]">
                    <FileDown className="w-3.5 h-3.5" strokeWidth={1.5} /> Export PDF
                </button>
            </div>

            {/* Summary */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {stats.map(({ icon: Icon, label, value }) => (
                    <div key={label} className="card text-center">
                        <Icon className="w-4 h-4 text-gray-600 mx-auto mb-2" strokeWidth={1.5} />
                        <div className="text-[20px] font-semibold text-slate-800 tracking-tight">{value}</div>
                        <div className="text-[10px] text-gray-600 mt-0.5 uppercase tracking-wider">{label}</div>
                    </div>
                ))}
            </div>

            {/* Chart */}
            {severityData.length > 0 && (
                <div className="card-glass">
                    <h3 className="text-[11px] font-medium text-gray-500 uppercase tracking-wider mb-4">Events by Severity</h3>
                    <ResponsiveContainer width="100%" height={180}>
                        <BarChart data={severityData} barCategoryGap="20%">
                            <XAxis dataKey="name" tick={{ fill: '#4b5563', fontSize: 10 }} axisLine={false} tickLine={false} />
                            <YAxis tick={{ fill: '#4b5563', fontSize: 10 }} axisLine={false} tickLine={false} width={30} />
                            <Tooltip contentStyle={{ background: '#1a1f2e', border: '1px solid rgba(255,255,255,.06)', borderRadius: 10, color: '#e5e7eb', fontSize: 12 }} cursor={{ fill: 'rgba(255,255,255,.02)' }} />
                            <Bar dataKey="value" fill="#3b82f6" radius={[6, 6, 0, 0]} />
                        </BarChart>
                    </ResponsiveContainer>
                </div>
            )}

            {/* Battery */}
            <div className="card-glass">
                <h3 className="text-[11px] font-medium text-gray-500 uppercase tracking-wider mb-4">Battery Profile</h3>
                <div className="flex items-center gap-4">
                    <div className="text-center w-16">
                        <Battery className="w-4 h-4 text-emerald-400 mx-auto mb-1" strokeWidth={1.5} />
                        <div className="text-[16px] font-semibold text-slate-800">{report.battery_start ?? '—'}%</div>
                        <div className="text-[9px] text-gray-600 uppercase">Start</div>
                    </div>
                    <div className="flex-1 h-2 bg-white/[0.03] rounded-full overflow-hidden">
                        <div className="h-full bg-gradient-to-r from-emerald-500 via-blue-500 to-red-500 rounded-full"
                            style={{ width: `${100 - (report.battery_usage ?? 0)}%` }} />
                    </div>
                    <div className="text-center w-16">
                        <Battery className="w-4 h-4 text-red-400 mx-auto mb-1" strokeWidth={1.5} />
                        <div className="text-[16px] font-semibold text-slate-800">{report.battery_end ?? '—'}%</div>
                        <div className="text-[9px] text-gray-600 uppercase">End</div>
                    </div>
                </div>
            </div>
        </div>
    );
}
