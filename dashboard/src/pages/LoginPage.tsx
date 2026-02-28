import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '@/store/authStore';
import { useTranslation } from 'react-i18next';
import { Shield, Eye, EyeOff, ArrowLeft, ArrowRight, Loader2 } from 'lucide-react';

export default function LoginPage() {
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const [showPw, setShowPw] = useState(false);
    const { t, i18n } = useTranslation();
    const { login, isLoading, error } = useAuthStore();
    const navigate = useNavigate();

    const isRtl = i18n.language.startsWith('ar');
    const ArrowIcon = isRtl ? ArrowLeft : ArrowRight;

    const submit = async (e: React.FormEvent) => {
        e.preventDefault();
        try { await login(username, password); navigate('/'); } catch { }
    };

    return (
        <div className="min-h-screen flex items-center justify-center p-4 relative overflow-hidden">
            {/* Background decorative glowing orbs */}
            <div className="absolute top-1/4 left-1/4 -translate-x-1/2 w-[600px] h-[600px] bg-emerald-500/10 rounded-full blur-[120px] pointer-events-none" />
            <div className="absolute bottom-1/4 right-1/4 w-[400px] h-[400px] bg-indigo-500/10 rounded-full blur-[100px] pointer-events-none" />

            <div className="w-full max-w-[420px] relative z-10">
                {/* Logo */}
                <div className="text-center mb-10">
                    <img
                        src="/assets/logo.png"
                        alt="DroneGuard Logo"
                        className="h-28 mx-auto -mb-2"
                    />
                </div>

                <form onSubmit={submit} className="space-y-6">
                    <div className="card-glass space-y-5">
                        <div>
                            <label className="block text-xs font-bold text-slate-500 uppercase tracking-widest mb-2 ms-1">{t('login.username')}</label>
                            <input
                                type="text" value={username} onChange={(e) => setUsername(e.target.value)}
                                className="input" placeholder={t('login.username_placeholder')} autoFocus required
                            />
                        </div>
                        <div>
                            <label className="block text-xs font-bold text-slate-500 uppercase tracking-widest mb-2 ms-1">{t('login.password')}</label>
                            <div className="relative">
                                <input
                                    type={showPw ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)}
                                    className="input pe-12" placeholder={t('login.password_placeholder')} required
                                />
                                <button type="button" onClick={() => setShowPw(!showPw)}
                                    className="absolute end-4 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors">
                                    {showPw ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                                </button>
                            </div>
                        </div>

                        {error && (
                            <div className="bg-red-50 border border-red-200 rounded-2xl p-4 text-sm font-semibold text-red-600 text-center shadow-sm">{error}</div>
                        )}
                    </div>

                    <button type="submit" disabled={isLoading || !username || !password}
                        className="btn btn-primary w-full h-14 text-sm shadow-xl hover:shadow-emerald-500/40">
                        {isLoading ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                            <>{t('login.sign_in')} <ArrowIcon className="w-3.5 h-3.5" /></>
                        )}
                    </button>
                </form>

                <p className="text-center text-xs font-semibold text-slate-400 mt-8">
                    {t('login.secured')}
                </p>
            </div>
        </div>
    );
}
