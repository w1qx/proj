import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '@/store/authStore';
import { Shield, Eye, EyeOff, ArrowRight, Loader2 } from 'lucide-react';

export default function LoginPage() {
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const [showPw, setShowPw] = useState(false);
    const { login, isLoading, error } = useAuthStore();
    const navigate = useNavigate();

    const submit = async (e: React.FormEvent) => {
        e.preventDefault();
        try { await login(username, password); navigate('/'); } catch { }
    };

    return (
        <div className="min-h-screen bg-[#0B0E14] flex items-center justify-center p-4 relative overflow-hidden">
            {/* Background grid + glow */}
            <div className="absolute inset-0 bg-[linear-gradient(rgba(59,130,246,.03)_1px,transparent_1px),linear-gradient(90deg,rgba(59,130,246,.03)_1px,transparent_1px)] bg-[size:64px_64px]" />
            <div className="absolute top-1/4 left-1/2 -translate-x-1/2 w-[600px] h-[600px] bg-blue-600/[0.07] rounded-full blur-[120px]" />
            <div className="absolute bottom-0 left-0 w-[400px] h-[400px] bg-indigo-600/[0.04] rounded-full blur-[100px]" />

            <div className="w-full max-w-[380px] relative z-10">
                {/* Logo */}
                <div className="text-center mb-10">
                    <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-blue-500 to-blue-700 flex items-center justify-center mx-auto mb-5 shadow-lg shadow-blue-600/20">
                        <Shield className="w-7 h-7 text-white" strokeWidth={1.5} />
                    </div>
                    <h1 className="text-[22px] font-semibold text-white tracking-tight">DroneGuard</h1>
                    <p className="text-[13px] text-gray-500 mt-1 tracking-wide">Security Command Center</p>
                </div>

                <form onSubmit={submit} className="space-y-5">
                    <div className="card-glass p-6 space-y-4">
                        <div>
                            <label className="block text-[11px] font-medium text-gray-500 uppercase tracking-wider mb-2">Username</label>
                            <input
                                type="text" value={username} onChange={(e) => setUsername(e.target.value)}
                                className="input" placeholder="Enter your username" autoFocus required
                            />
                        </div>
                        <div>
                            <label className="block text-[11px] font-medium text-gray-500 uppercase tracking-wider mb-2">Password</label>
                            <div className="relative">
                                <input
                                    type={showPw ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)}
                                    className="input pr-10" placeholder="Enter your password" required
                                />
                                <button type="button" onClick={() => setShowPw(!showPw)}
                                    className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-600 hover:text-gray-400 transition-colors">
                                    {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                                </button>
                            </div>
                        </div>

                        {error && (
                            <div className="bg-red-500/[0.06] border border-red-500/10 rounded-lg p-3 text-[12px] text-red-400">{error}</div>
                        )}
                    </div>

                    <button type="submit" disabled={isLoading || !username || !password}
                        className="btn-primary w-full h-11 text-[13px]">
                        {isLoading ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                            <>Sign in <ArrowRight className="w-3.5 h-3.5" /></>
                        )}
                    </button>
                </form>

                <p className="text-center text-[11px] text-gray-600 mt-8">
                    Secured with end-to-end encryption
                </p>
            </div>
        </div>
    );
}
