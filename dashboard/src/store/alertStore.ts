import { create } from 'zustand';
import api from '@/services/api';
import type { Alert, AlertWSPayload, Paginated, Severity } from '@/types/api';

interface AlertFilters {
    severity?: Severity; drone_id?: string; acknowledged?: boolean;
    date_from?: string; date_to?: string; page: number;
}

interface AlertState {
    alerts: Alert[];
    liveAlerts: AlertWSPayload[];
    total: number;
    pages: number;
    unreadCount: number;
    filters: AlertFilters;
    isLoading: boolean;
    fetchAlerts: () => Promise<void>;
    setFilters: (f: Partial<AlertFilters>) => void;
    addLiveAlert: (a: AlertWSPayload) => void;
    acknowledgeAlert: (id: string, notes?: string) => Promise<void>;
    deleteAlert: (id: string) => Promise<void>;
    clearLive: () => void;
}

export const useAlertStore = create<AlertState>((set, get) => ({
    alerts: [], liveAlerts: [], total: 0, pages: 0, unreadCount: 0,
    filters: { page: 1 },
    isLoading: false,

    fetchAlerts: async () => {
        set({ isLoading: true });
        const f = get().filters;
        const params: Record<string, string | number | boolean> = { page: f.page, page_size: 20 };
        if (f.severity) params.severity = f.severity;
        if (f.drone_id) params.drone_id = f.drone_id;
        if (f.acknowledged !== undefined) params.acknowledged = f.acknowledged;
        if (f.date_from) params.date_from = f.date_from;
        if (f.date_to) params.date_to = f.date_to;
        try {
            const { data } = await api.get<Paginated<Alert>>('/alerts', { params });
            set({ alerts: data.items, total: data.total, pages: data.pages, isLoading: false });
        } catch { set({ isLoading: false }); }
    },

    setFilters: (f) => set((s) => ({ filters: { ...s.filters, ...f, page: f.page ?? 1 } })),

    addLiveAlert: (a) => set((s) => ({
        liveAlerts: [a, ...s.liveAlerts].slice(0, 50),
        unreadCount: s.unreadCount + 1,
    })),

    acknowledgeAlert: async (id, notes) => {
        await api.patch(`/alerts/${id}/acknowledge`, { notes });
        set((s) => ({ alerts: s.alerts.map((a) => a.id === id ? { ...a, acknowledged: true } : a) }));
    },

    deleteAlert: async (id) => {
        await api.delete(`/alerts/${id}`);
        set((s) => ({ alerts: s.alerts.filter((a) => a.id !== id), total: s.total - 1 }));
    },

    clearLive: () => set({ liveAlerts: [], unreadCount: 0 }),
}));
