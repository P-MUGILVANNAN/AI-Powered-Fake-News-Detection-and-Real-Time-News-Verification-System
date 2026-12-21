import React, { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { APP_CONFIG } from '../config/appConfig';
import { useAuth } from '../context/AuthContext';

export default function PublicLayout() {
  const { isAuthenticated, isAdmin } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const { pathname } = useLocation();

  const handleHowItWorksClick = (e) => {
    setMobileOpen(false);
    if (pathname === '/') {
      e.preventDefault();
      document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const navItems = [
    { to: '/', label: 'Home' },
    { to: '/features', label: 'Features' },
    { to: '/#how-it-works', label: 'How It Works' },
    { to: '/about', label: 'About' },
    { to: '/faq', label: 'FAQ' },
  ];

  const dashboardPath = isAdmin ? '/admin/dashboard' : '/app/dashboard';

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-textPrimary">
      <header className="sticky top-0 z-40 bg-white border-b border-borderSubtle shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center">
            <div className="leading-tight">
              <div className="font-bold text-navy text-base tracking-tight">{APP_CONFIG.appName}</div>
              <div className="text-[10px] font-medium text-textSecondary uppercase tracking-wider">
                News Verification
              </div>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-1" aria-label="Primary navigation">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                onClick={item.to === '/#how-it-works' ? handleHowItWorksClick : undefined}
                className={({ isActive }) =>
                  `px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive && item.to !== '/#how-it-works'
                      ? 'bg-blue-50 text-primary'
                      : 'text-textSecondary hover:text-navy hover:bg-slate-50'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden md:flex items-center gap-2.5">
            {isAuthenticated ? (
              <Link
                to={dashboardPath}
                className="px-4 py-2 text-sm font-medium rounded-lg bg-primary text-white hover:bg-blue-700 shadow-sm"
              >
                Open Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-3.5 py-2 text-sm font-medium text-textPrimary hover:text-primary rounded-lg hover:bg-slate-50"
                >
                  Login
                </Link>
                <Link
                  to="/register"
                  className="px-4 py-2 text-sm font-medium rounded-lg bg-primary text-white hover:bg-blue-700 shadow-sm"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen(!mobileOpen)}
            aria-label="Toggle navigation menu"
            className="md:hidden p-2 rounded-lg text-textSecondary hover:bg-slate-100"
          >
            {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {mobileOpen && (
          <div className="md:hidden border-t border-borderSubtle bg-white px-4 py-4 space-y-1.5">
            {navItems.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                onClick={item.to === '/#how-it-works' ? handleHowItWorksClick : () => setMobileOpen(false)}
                className="block px-3 py-2 rounded-lg text-sm font-medium text-textPrimary hover:bg-slate-50 hover:text-primary"
              >
                {item.label}
              </Link>
            ))}
            <div className="pt-3 border-t border-borderSubtle flex gap-2">
              {isAuthenticated ? (
                <Link
                  to={dashboardPath}
                  onClick={item.to === '/#how-it-works' ? handleHowItWorksClick : () => setMobileOpen(false)}
                  className="w-full text-center px-4 py-2 text-sm font-medium rounded-lg bg-primary text-white"
                >
                  Open Dashboard
                </Link>
              ) : (
                <>
                  <Link
                    to="/login"
                    onClick={item.to === '/#how-it-works' ? handleHowItWorksClick : () => setMobileOpen(false)}
                    className="flex-1 text-center px-3 py-2 text-sm font-medium border border-borderSubtle rounded-lg"
                  >
                    Login
                  </Link>
                  <Link
                    to="/register"
                    onClick={item.to === '/#how-it-works' ? handleHowItWorksClick : () => setMobileOpen(false)}
                    className="flex-1 text-center px-3 py-2 text-sm font-medium rounded-lg bg-primary text-white"
                  >
                    Get Started
                  </Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="bg-navy text-slate-300 border-t border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 grid grid-cols-1 md:grid-cols-3 gap-8 text-sm">
          <div>
            <div className="text-white font-semibold text-base">
              <span>{APP_CONFIG.fullProductName}</span>
            </div>
            <p className="mt-3 text-slate-400 leading-relaxed">{APP_CONFIG.academicTitle}</p>
            <p className="mt-2 text-xs text-slate-500">{APP_CONFIG.tagline}</p>
          </div>
          <div>
            <h4 className="font-semibold text-white mb-3">Platform</h4>
            <ul className="space-y-2">
              <li><Link to="/features" className="hover:text-white transition-colors">Features</Link></li>
              <li><Link to="/#how-it-works" onClick={handleHowItWorksClick} className="hover:text-white transition-colors">How It Works</Link></li>
              <li><Link to="/model-performance" className="hover:text-white transition-colors">Model Performance</Link></li>
              <li><Link to="/about" className="hover:text-white transition-colors">About Project</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="font-semibold text-white mb-3">Governance & Legal</h4>
            <ul className="space-y-2">
              <li><Link to="/privacy" className="hover:text-white transition-colors">Privacy Policy</Link></li>
              <li><Link to="/terms" className="hover:text-white transition-colors">Terms of Use</Link></li>
              <li><Link to="/app/feedback" className="hover:text-white transition-colors">Feedback & Contact</Link></li>
            </ul>
          </div>
        </div>
        <div className="border-t border-slate-800 py-4 text-center text-xs text-slate-500">
          Final-Year Engineering Project • {APP_CONFIG.appName} v{APP_CONFIG.version}
        </div>
      </footer>
    </div>
  );
}
