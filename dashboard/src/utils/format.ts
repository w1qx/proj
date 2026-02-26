export function formatTime(iso: string) {
    return new Date(iso).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
}
export function formatDate(iso: string) {
    return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}
export function formatDateTime(iso: string) {
    return `${formatDate(iso)} ${formatTime(iso)}`;
}
export function timeAgo(iso: string) {
    const s = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
    if (s < 60) return `${s}s ago`;
    if (s < 3600) return `${Math.floor(s / 60)}m ago`;
    if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
    return `${Math.floor(s / 86400)}d ago`;
}
export function severityColor(s: string) {
    const map: Record<string, string> = {
        CRITICAL: 'badge-critical', HIGH: 'badge-high', MEDIUM: 'badge-medium',
        LOW: 'badge-low', OPERATIONAL: 'badge-operational',
    };
    return map[s] || 'badge-low';
}
export function statusColor(s: string) {
    return s === 'active' ? 'badge-online' : 'badge-offline';
}
export function clamp(v: number, min: number, max: number) { return Math.max(min, Math.min(max, v)); }
