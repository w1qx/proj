/* ── TypeScript interfaces matching backend Pydantic schemas ── */

// Auth
export interface LoginRequest { username: string; password: string; }
export interface TokenResponse { access_token: string; refresh_token: string; token_type: string; expires_in: number; }
export interface User { id: string; username: string; email: string; role: 'admin' | 'operator'; is_active: boolean; created_at: string; }

// Drones
export interface Drone {
    id: string; name: string; serial_number: string;
    facility_id?: string; region?: string; status: 'active' | 'inactive' | 'maintenance';
    model?: string; created_at: string;
}

// Telemetry
export interface GPS { lat: number; lon: number; alt: number; hdop?: number; }
export interface DetectionBbox { x: number; y: number; w: number; h: number; }
export interface TelemetryDetection { type: string; confidence: number; bbox?: DetectionBbox; }
export interface TelemetryPayload {
    drone_id: string; timestamp: string; gps: GPS;
    battery_level: number; velocity?: number; heading?: number;
    detections: TelemetryDetection[];
}

// Alerts
export type Severity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'OPERATIONAL';
export interface Alert {
    id: string; drone_id: string; mission_id?: string;
    severity: Severity; rule_type: string; title: string;
    description?: string; evidence?: Record<string, unknown>;
    acknowledged: boolean; acknowledged_by?: string; acknowledged_at?: string;
    created_at: string;
}
export interface AlertWSPayload {
    alert_id: string; severity: Severity; rule_type: string;
    title: string; drone_id: string; timestamp: string;
    report_url?: string; image_url?: string;
}

// Missions
export interface Mission {
    id: string; drone_id: string; operator_id: string;
    status: 'active' | 'completed' | 'aborted';
    started_at: string; ended_at?: string;
    area_geojson?: GeoJSON.FeatureCollection; notes?: string;
    created_at: string;
}
export interface MissionReport {
    mission_id: string; drone_id: string; operator_id: string;
    status: string; started_at: string; ended_at?: string;
    duration_seconds?: number; area_geojson?: unknown;
    total_detections: number; events_by_severity: Record<string, number>;
    battery_start?: number; battery_end?: number; battery_usage?: number;
    telemetry_count: number;
}

// Stats
export interface StatsResponse {
    period: string; total_telemetry: number; total_alerts: number;
    alerts_by_severity: Record<string, number>; alerts_by_rule: Record<string, number>;
    active_drones: number; active_missions: number;
    avg_battery?: number; top_detection_types: { type: string; count: number }[];
}

// Paginated
export interface Paginated<T> {
    items: T[]; total: number; page: number; page_size: number; pages: number;
}
