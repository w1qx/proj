import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { lazy, Suspense } from 'react';
import AppLayout from '@/components/layout/AppLayout';
import ProtectedRoute from '@/components/auth/ProtectedRoute';
import LoginPage from '@/pages/LoginPage';

// Lazy-loaded pages for performance
const DashboardPage = lazy(() => import('@/pages/DashboardPage'));
const DronesPage = lazy(() => import('@/pages/DronesPage'));
const DroneDetailPage = lazy(() => import('@/pages/DroneDetailPage'));
const AlertsPage = lazy(() => import('@/pages/AlertsPage'));
const LiveMonitorPage = lazy(() => import('@/pages/LiveMonitorPage'));
const MissionsPage = lazy(() => import('@/pages/MissionsPage'));
const MissionReportPage = lazy(() => import('@/pages/MissionReportPage'));
const SettingsPage = lazy(() => import('@/pages/SettingsPage'));

function Loader() {
    return (
        <div className="flex items-center justify-center py-20">
            <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
        </div>
    );
}

export default function App() {
    return (
        <BrowserRouter>
            <Suspense fallback={<Loader />}>
                <Routes>
                    <Route path="/login" element={<LoginPage />} />
                    <Route path="/" element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
                        <Route index element={<DashboardPage />} />
                        <Route path="drones" element={<DronesPage />} />
                        <Route path="drones/:id" element={<DroneDetailPage />} />
                        <Route path="alerts" element={<AlertsPage />} />
                        <Route path="monitor" element={<LiveMonitorPage />} />
                        <Route path="missions" element={<MissionsPage />} />
                        <Route path="missions/:id" element={<MissionReportPage />} />
                        <Route path="settings" element={<SettingsPage />} />
                    </Route>
                </Routes>
            </Suspense>
        </BrowserRouter>
    );
}
