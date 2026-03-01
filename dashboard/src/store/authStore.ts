import { create } from 'zustand';
import api from '@/services/api';
import type { User, TokenResponse } from '@/types/api';

/** Decode a JWT payload (no verification — just reads the JSON body). */
function decodeJwtPayload(token: string): Record<string, unknown> | null {
    try {
        const base64 = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
        return JSON.parse(atob(base64));
    } catch { return null; }
}

interface AuthState {
    user: User | null;
    token: string | null;
    refreshToken: string | null;
    isLoading: boolean;
    error: string | null;
    login: (username: string, password: string) => Promise<void>;
    logout: () => void;
    setTokens: (access: string, refresh: string) => void;
    fetchUser: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
    user: null,
    token: null,
    refreshToken: null,
    isLoading: false,
    error: null,

    login: async (username, password) => {
        set({ isLoading: true, error: null });
        try {
            const { data } = await api.post<TokenResponse>('/auth/login', { username, password });
            set({ token: data.access_token, refreshToken: data.refresh_token, isLoading: false });

            // Immediately extract user info from JWT so role is available right away
            const payload = decodeJwtPayload(data.access_token);
            if (payload) {
                set({
                    user: {
                        id: payload.sub as string,
                        username,
                        role: (payload.role as 'admin' | 'operator') || 'operator',
                        email: '',
                        is_active: true,
                        created_at: new Date().toISOString(),
                    },
                });
            }

            // Then fetch full user profile in the background
            await get().fetchUser();
        } catch (e: any) {
            set({ isLoading: false, error: e.response?.data?.detail || 'Login failed' });
            throw e;
        }
    },

    logout: () => { set({ user: null, token: null, refreshToken: null }); },

    setTokens: (access, refresh) => { set({ token: access, refreshToken: refresh }); },

    fetchUser: async () => {
        try {
            const { data } = await api.get<User>('/auth/me');
            set({ user: data });
        } catch { /* /me may not exist — JWT decode fallback already set user */ }
    },
}));
