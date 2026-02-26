import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import Topbar from './Topbar';

export default function AppLayout() {
    return (
        <div className="min-h-screen bg-[#0B0E14]">
            <Sidebar />
            <div className="ml-[220px]">
                <Topbar />
                <main className="p-6">
                    <Outlet />
                </main>
            </div>
        </div>
    );
}
