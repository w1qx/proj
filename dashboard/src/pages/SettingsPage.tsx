import { useAuthStore } from '@/store/authStore';
import { useTranslation } from 'react-i18next';
import { User, Shield, MapPinned, Sliders, Plug, AlertTriangle, Mail, Phone, Link2, Cloud, Lock } from 'lucide-react';

export default function SettingsPage() {
    const { t } = useTranslation();
    const user = useAuthStore((s) => s.user);
    const isAdmin = user?.role === 'admin';

    return (
        <div className="space-y-5 animate-fade-in max-w-3xl">
            <div>
                <h1 className="text-[18px] font-semibold text-slate-800 tracking-tight">{t('settings.title')}</h1>
                <p className="text-[12px] text-gray-600 mt-0.5">{t('settings.subtitle')}</p>
            </div>

            {/* Profile */}
            <div className="card-glass">
                <div className="flex items-center gap-3 mb-5">
                    <User className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                    <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">{t('settings.profile')}</h2>
                </div>
                <div className="grid grid-cols-2 gap-3">
                    {[
                        { label: t('settings.lbl_username'), value: user?.username },
                        { label: t('settings.lbl_email'), value: user?.email },
                        { label: t('settings.lbl_role'), value: user?.role },
                        { label: t('settings.lbl_status'), value: t('settings.status_active'), accent: 'text-emerald-400' },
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
                            <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">{t('settings.user_management')}</h2>
                        </div>
                        <p className="text-[12px] text-gray-500 mb-4">{t('settings.user_desc')}</p>
                        <div className="flex gap-2">
                            <button className="btn-primary text-[12px]">{t('settings.add_user')}</button>
                            <button className="btn-outline text-[12px]">{t('settings.view_all')}</button>
                        </div>
                    </div>

                    {/* Geofences */}
                    <div className="card-glass">
                        <div className="flex items-center gap-3 mb-4">
                            <MapPinned className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                            <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">{t('settings.geofences')}</h2>
                        </div>
                        <p className="text-[12px] text-gray-500 mb-4">{t('settings.geofences_desc')}</p>
                        <button className="btn-outline text-[12px]">{t('settings.configure')}</button>
                    </div>

                    {/* Rules */}
                    <div className="card-glass">
                        <div className="flex items-center gap-3 mb-4">
                            <Sliders className="w-4 h-4 text-gray-600" strokeWidth={1.5} />
                            <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">{t('settings.alert_rules')}</h2>
                        </div>
                        <div className="space-y-2">
                            {[
                                { icon: AlertTriangle, rule: t('settings.rule_battery'), threshold: t('settings.rule_battery_desc') },
                                { icon: User, rule: t('settings.rule_crowd'), threshold: t('settings.rule_crowd_desc') },
                                { icon: AlertTriangle, rule: t('settings.rule_fire'), threshold: t('settings.rule_fire_desc') },
                                { icon: Shield, rule: t('settings.rule_weapons'), threshold: t('settings.rule_weapons_desc') },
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
                            <h2 className="text-[12px] font-medium text-gray-400 uppercase tracking-wider">{t('settings.integrations')}</h2>
                        </div>
                        <div className="space-y-2">
                            {[
                                { icon: Cloud, name: t('settings.int_s3'), status: t('settings.status_connected'), ok: true },
                                { icon: Mail, name: t('settings.int_email'), status: t('settings.status_configured'), ok: true },
                                { icon: Phone, name: t('settings.int_sms'), status: t('settings.status_unconfigured'), ok: false },
                                { icon: Link2, name: t('settings.int_webhook'), status: t('settings.status_unconfigured'), ok: false },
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
                    <p className="text-[12px] text-amber-400/80">{t('settings.admin_required')}</p>
                </div>
            )}
        </div>
    );
}
