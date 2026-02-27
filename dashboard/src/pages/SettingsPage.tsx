import { useAuthStore } from '@/store/authStore';
import { User, Shield, MapPinned, Sliders, Plug, AlertTriangle, Mail, Phone, Link2, Cloud, Lock } from 'lucide-react';

export default function SettingsPage() {
    const user = useAuthStore((s) => s.user);
    const isAdmin = user?.role === 'admin';

    return (
        <div className="space-y-5 animate-fade-in max-w-3xl">
            <div>
                <h1 className="text-[18px] font-semibold text-slate-800 tracking-tight">الإعدادات</h1>
                <p className="text-[12px] text-gray-600 mt-0.5">تكوين النظام والتفضيلات</p>
            </div>

            {/* Profile */}
            <div className="card-glass">
                <div className="flex items-center gap-3 mb-5">
                    <User className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                    <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">الملف الشخصي</h2>
                </div>
                <div className="grid grid-cols-2 gap-3">
                    {[
                        { label: 'اسم المستخدم', value: user?.username },
                        { label: 'البريد الإلكتروني', value: user?.email },
                        { label: 'الدور', value: user?.role },
                        { label: 'الحالة', value: 'نشط', accent: 'text-emerald-400' },
                    ].map((f) => (
                        <div key={f.label} className="bg-white/[0.02] rounded-lg p-3 border border-white/[0.03]">
                            <div className="text-[9px] text-gray-600 uppercase tracking-wider mb-1">{f.label}</div>
                            <div className={`text-[13px] font-medium capitalize ${f.accent || 'text-slate-800'}`}>{f.value || '—'}</div>
                        </div>
                    ))}
                </div>
            </div>

            {isAdmin ? (
                <>
                    {/* Users */}
                    <div className="card-glass">
                        <div className="flex items-center gap-3 mb-4">
                            <Shield className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                            <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">إدارة المستخدمين</h2>
                        </div>
                        <p className="text-[12px] text-gray-500 mb-4">إدارة حسابات المشغلين والمسؤولين.</p>
                        <div className="flex gap-2">
                            <button className="btn-primary text-[12px]">إضافة مستخدم</button>
                            <button className="btn-outline text-[12px]">عرض الكل</button>
                        </div>
                    </div>

                    {/* Geofences */}
                    <div className="card-glass">
                        <div className="flex items-center gap-3 mb-4">
                            <MapPinned className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                            <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">السياجات الجغرافية</h2>
                        </div>
                        <p className="text-[12px] text-gray-500 mb-4">تحديد المناطق المحظورة ومناطق التنبيه.</p>
                        <button className="btn-outline text-[12px]">تكوين</button>
                    </div>

                    {/* Rules */}
                    <div className="card-glass">
                        <div className="flex items-center gap-3 mb-4">
                            <Sliders className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                            <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">قواعد التنبيه</h2>
                        </div>
                        <div className="space-y-2">
                            {[
                                { icon: AlertTriangle, rule: 'بطارية منخفضة', threshold: 'أقل من 20%' },
                                { icon: User, rule: 'اكتشاف الحشود', threshold: '≥ 5 أشخاص' },
                                { icon: AlertTriangle, rule: 'حريق / دخان', threshold: 'أي اكتشاف' },
                                { icon: Shield, rule: 'اكتشاف أسلحة', threshold: 'أي اكتشاف' },
                            ].map((r) => (
                                <div key={r.rule} className="flex items-center justify-between bg-white/[0.02] border border-white/[0.03] rounded-lg px-4 py-3">
                                    <div className="flex items-center gap-2.5">
                                        <r.icon className="w-3.5 h-3.5 text-gray-600" strokeWidth={1.5} />
                                        <span className="text-[12px] text-gray-300">{r.rule}</span>
                                    </div>
                                    <span className="text-[10px] text-gray-600 font-mono">{r.threshold}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Integrations */}
                    <div className="card-glass">
                        <div className="flex items-center gap-3 mb-4">
                            <Plug className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                            <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">التكاملات</h2>
                        </div>
                        <div className="space-y-2">
                            {[
                                { icon: Cloud, name: 'تخزين وسائط S3', status: 'متصل', ok: true },
                                { icon: Mail, name: 'إشعارات البريد الإلكتروني', status: 'تم التكوين', ok: true },
                                { icon: Phone, name: 'تنبيهات SMS', status: 'غير مكوّن', ok: false },
                                { icon: Link2, name: 'الخطاف الويب (Webhook)', status: 'غير مكوّن', ok: false },
                            ].map((i) => (
                                <div key={i.name} className="flex items-center justify-between bg-white/[0.02] border border-white/[0.03] rounded-lg px-4 py-3">
                                    <div className="flex items-center gap-2.5">
                                        <i.icon className="w-3.5 h-3.5 text-gray-600" strokeWidth={1.5} />
                                        <span className="text-[12px] text-gray-300">{i.name}</span>
                                    </div>
                                    <span className={`text-[10px] ${i.ok ? 'text-emerald-400' : 'text-gray-600'}`}>{i.status}</span>
                                </div>
                            ))}
                        </div>
                    </div>
                </>
            ) : (
                <div className="card flex items-center gap-3 bg-amber-500/[0.03] border-amber-500/10">
                    <Lock className="w-4 h-4 text-amber-500/60" strokeWidth={1.5} />
                    <p className="text-[12px] text-amber-400/80">مطلوب وصول المسؤول لتكوين النظام.</p>
                </div>
            )}
        </div>
    );
}
