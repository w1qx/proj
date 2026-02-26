import { useAuthStore } from '@/store/authStore';
import { useAlertStore } from '@/store/alertStore';
import type { AlertWSPayload } from '@/types/api';

type WSStatus = 'connecting' | 'connected' | 'disconnected';

class AlertWebSocket {
    private ws: WebSocket | null = null;
    private url = '';
    private retries = 0;
    private maxRetries = 10;
    private timer: ReturnType<typeof setTimeout> | null = null;
    status: WSStatus = 'disconnected';
    onStatusChange?: (s: WSStatus) => void;

    connect(droneId?: string) {
        const token = useAuthStore.getState().token;
        if (!token) return;

        const base = `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws/alerts`;
        const params = new URLSearchParams({ token });
        if (droneId) params.set('drone_id', droneId);
        this.url = `${base}?${params}`;

        this.setStatus('connecting');
        this.ws = new WebSocket(this.url);

        this.ws.onopen = () => { this.retries = 0; this.setStatus('connected'); this.startPing(); };

        this.ws.onmessage = (e) => {
            if (e.data === 'pong') return;
            try {
                const payload: AlertWSPayload = JSON.parse(e.data);
                useAlertStore.getState().addLiveAlert(payload);
            } catch { /* ignore non-JSON */ }
        };

        this.ws.onclose = () => { this.setStatus('disconnected'); this.scheduleReconnect(); };
        this.ws.onerror = () => { this.ws?.close(); };
    }

    disconnect() {
        if (this.timer) clearTimeout(this.timer);
        this.ws?.close();
        this.ws = null;
        this.setStatus('disconnected');
    }

    private setStatus(s: WSStatus) { this.status = s; this.onStatusChange?.(s); }

    private startPing() {
        const ping = () => {
            if (this.ws?.readyState === WebSocket.OPEN) {
                this.ws.send('ping');
                this.timer = setTimeout(ping, 25000);
            }
        };
        this.timer = setTimeout(ping, 25000);
    }

    private scheduleReconnect() {
        if (this.retries >= this.maxRetries) return;
        const delay = Math.min(1000 * 2 ** this.retries, 30000);
        this.retries++;
        this.timer = setTimeout(() => this.connect(), delay);
    }
}

export const alertWS = new AlertWebSocket();
