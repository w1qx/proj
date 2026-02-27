import { Outlet } from 'react-router-dom';
import Topbar from './Topbar';

export default function AppLayout() {
    return (
        <div className="min-h-screen relative overflow-hidden">
            {/* The background gradient is handled in index.css body layer */}

            {/* Top Navigation Island */}
            <div className="pt-6 px-6 relative z-30">
                <Topbar />
            </div>

            {/* Main Content Area */}
            <main className="p-6 relative z-10 max-w-[1600px] mx-auto">
                <Outlet />
            </main>
        </div>
    );
}
