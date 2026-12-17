import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { Battery, LayoutDashboard, List, LogOut, PlusCircle, Zap } from 'lucide-react';
import { setToken } from '../api';

const nav = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/batteries', label: 'Battery Registry', icon: List },
  { to: '/register', label: 'Register Battery', icon: PlusCircle },
];

export default function Layout() {
  const navigate = useNavigate();
  return (
    <div className="min-h-screen flex">
      <aside className="w-60 shrink-0 border-r border-white/5 bg-charcoal/60 p-4 flex flex-col">
        <div className="flex items-center gap-2 px-2 mb-8">
          <Zap className="text-cyan-accent" size={22} />
          <div>
            <div className="font-bold tracking-tight">BatteryDNA</div>
            <div className="text-[10px] text-muted leading-tight">Every battery has a story.</div>
          </div>
        </div>
        {nav.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2 rounded-lg text-sm mb-1 transition ${
                isActive ? 'bg-cyan-accent/15 text-cyan-accent' : 'text-muted hover:text-white hover:bg-white/5'}`}>
            <Icon size={16} /> {label}
          </NavLink>
        ))}
        <button onClick={() => { setToken(null); navigate('/login'); }}
          className="mt-auto flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-muted hover:text-white hover:bg-white/5">
          <LogOut size={16} /> Sign out
        </button>
      </aside>
      <main className="flex-1 p-6 max-w-7xl mx-auto w-full">
        <Outlet />
      </main>
    </div>
  );
}

export { Battery };
