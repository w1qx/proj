import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { useAuthStore } from '@/store/authStore';

const api = axios.create({ baseURL: '/api/v1', timeout: 15000 });

// ── Request: attach JWT ──
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
    const token = useAuthStore.getState().token;
    if (token) config.headers.Authorization = `Bearer ${token}`;
    return config;
});

// ── Response: auto-refresh on 401 ──
let isRefreshing = false;
let pendingQueue: Array<{ resolve: (t: string) => void; reject: (e: unknown) => void }> = [];

api.interceptors.response.use(
    (res) => res,
    async (error: AxiosError) => {
        const original = error.config;
        if (!original || error.response?.status !== 401) return Promise.reject(error);

        const store = useAuthStore.getState();
        if (!store.refreshToken) { store.logout(); return Promise.reject(error); }

        if (isRefreshing) {
            return new Promise((resolve, reject) => {
                pendingQueue.push({
                    resolve: (t: string) => { original.headers.Authorization = `Bearer ${t}`; resolve(api(original)); },
                    reject,
                });
            });
        }

        isRefreshing = true;
        try {
            const { data } = await axios.post('/api/v1/auth/refresh', { refresh_token: store.refreshToken });
            store.setTokens(data.access_token, data.refresh_token);
            original.headers.Authorization = `Bearer ${data.access_token}`;
            pendingQueue.forEach((p) => p.resolve(data.access_token));
            return api(original);
        } catch {
            store.logout();
            pendingQueue.forEach((p) => p.reject(error));
            return Promise.reject(error);
        } finally {
            isRefreshing = false;
            pendingQueue = [];
        }
    },
);

export default api;
