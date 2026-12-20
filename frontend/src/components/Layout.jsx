import { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { Shield, LayoutDashboard, Search, GraduationCap, FileCheck, LogOut, Menu, X } from 'lucide-react';
import { useAuth } from '../context/useAuth';

// Navigation reflects the role in the profile. FastAPI enforces access on each request.
const NAV_ITEMS = {
  ADMIN: [
    { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { path: '/certificates', label: 'Manage Certificates', icon: GraduationCap },
    { path: '/verifications', label: 'Verification History', icon: FileCheck },
  ],
  USER: [
    { path: '/verify', label: 'Verify Certificate', icon: Search },
    { path: '/verifications', label: 'My History', icon: FileCheck },
  ],
};

export default function Layout({ children }) {
  const { user, logout } = useAuth();
  // Only the mobile menu needs a toggle. Desktop users always see the sidebar.
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="min-h-screen lg:flex">
      <aside className="sticky top-0 z-30 bg-slate-900 border-b lg:border-r border-slate-800 lg:h-screen lg:w-64 lg:shrink-0 lg:flex lg:flex-col"
        onKeyDown={event => { if (event.key === 'Escape') setMenuOpen(false); }}>
        <div className="flex items-center gap-3 px-4 py-3 lg:p-5 lg:border-b lg:border-slate-800">
          <Shield className="shrink-0 text-brand-400" size={28} />
          <div>
            <span className="font-display font-bold text-white text-lg">DegreeGuard</span>
            <p className="text-xs text-slate-400">Academic Certificate Verification System</p>
          </div>
          <button className="btn-ghost ml-auto lg:hidden" aria-label="Navigation menu"
            aria-expanded={menuOpen} aria-controls="account-menu" onClick={() => setMenuOpen(!menuOpen)}>
            {menuOpen ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>
        <div id="account-menu" className={`${menuOpen ? 'flex' : 'hidden'} lg:flex flex-col flex-1 max-h-[70dvh] lg:max-h-none overflow-y-auto`}>
          <nav aria-label="Main" className="flex-1 p-3 space-y-1">
            {NAV_ITEMS[user.role].map(item => (
              <NavLink key={item.path} to={item.path} onClick={() => setMenuOpen(false)}
                className="flex items-center gap-3 px-3 py-3 rounded-lg text-sm font-medium text-slate-300 hover:bg-slate-800 aria-[current=page]:bg-brand-600/20 aria-[current=page]:text-brand-300">
                <item.icon size={18} />
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-2 p-4 border-t border-slate-800">
            <div className="flex-1 min-w-0">
              <p className="truncate text-sm font-medium">{user.full_name}</p>
              <p className="text-xs text-slate-400">{user.role}</p>
            </div>
            <button onClick={logout} className="btn-ghost flex items-center gap-2 text-sm">
              <LogOut size={16} /> Logout
            </button>
          </div>
        </div>
      </aside>
      <main className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 max-w-screen-2xl">
        {children}
      </main>
    </div>
  );
}
