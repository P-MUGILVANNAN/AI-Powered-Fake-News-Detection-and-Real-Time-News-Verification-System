import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  SearchCheck,
  ShieldAlert,
  History,
  Bookmark,
  BarChart3,
  FileText,
  MessageSquare,
  Bell,
  User,
  Settings,
  Users,
  Database,
  Globe,
  Activity,
  ClipboardList,
  Layers,
  LogOut,
  Menu,
  X,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  Radio,
  HelpCircle,
  BookOpen,
} from 'lucide-react';
import { APP_CONFIG } from '../config/appConfig';
import { useAuth } from '../context/AuthContext';
import api from '../services/api';

const USER_SECTIONS = [
  {
    title: 'Workspace',
    items: [
      { to: '/app/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/app/analyze', label: 'Analyze News', icon: SearchCheck },
      { to: '/app/verify', label: 'Verify Claim', icon: ShieldAlert },
      { to: '/app/live-news', label: 'Live News', icon: Radio },
    ],
  },
  {
    title: 'My Activity',
    items: [
      { to: '/app/history', label: 'Prediction History', icon: History },
      { to: '/app/bookmarks', label: 'Saved Analyses', icon: Bookmark },
      { to: '/app/reports', label: 'Reports', icon: FileText },
    ],
  },
  {
    title: 'Intelligence',
    items: [
      { to: '/app/models', label: 'Model Performance', icon: BarChart3 },
      { to: '/how-it-works', label: 'How It Works', icon: BookOpen },
    ],
  },
  {
    title: 'Account',
    items: [
      { to: '/app/notifications', label: 'Notifications', icon: Bell },
      { to: '/app/feedback', label: 'Feedback', icon: MessageSquare },
      { to: '/app/profile', label: 'Profile', icon: User },
      { to: '/app/settings', label: 'Settings', icon: Settings },
      { to: '/app/help', label: 'Help Center', icon: HelpCircle },
    ],
  },
];

const ADMIN_SECTIONS = [
  {
    title: 'Overview',
    items: [
      { to: '/admin/dashboard', label: 'Admin Overview', icon: LayoutDashboard },
      { to: '/admin/users', label: 'User Management', icon: Users },
    ],
  },
  {
    title: 'Moderation',
    items: [
      { to: '/admin/analyses', label: 'All Analyses', icon: SearchCheck },
      { to: '/admin/verifications', label: 'Verifications', icon: ShieldAlert },
      { to: '/admin/feedback', label: 'Feedback Review', icon: MessageSquare },
    ],
  },
  {
    title: 'ML & Sources',
    items: [
      { to: '/admin/models', label: 'Model Versions', icon: Layers },
      { to: '/admin/datasets', label: 'Datasets', icon: Database },
      { to: '/admin/sources', label: 'Verification Sources', icon: Globe },
    ],
  },
  {
    title: 'System',
    items: [
      { to: '/admin/reports', label: 'Admin Reports', icon: FileText },
      { to: '/admin/audit-logs', label: 'Audit Logs', icon: ClipboardList },
      { to: '/admin/system-health', label: 'System Health', icon: Activity },
      { to: '/admin/settings', label: 'System Settings', icon: Settings },
    ],
  },
];

export default function AppLayout({ mode = 'user' }) {
  const { user, logout, isAdmin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifOpen, setNotifOpen] = useState(false);
  const [recentNotifs, setRecentNotifs] = useState([]);
  const [profileOpen, setProfileOpen] = useState(false);

  const sections = mode === 'admin' ? ADMIN_SECTIONS : USER_SECTIONS;

  // Redirect to Dashboard whenever a workspace page is browser-refreshed
  useEffect(() => {
    const navEntry = performance.getEntriesByType?.('navigation')?.[0];
    if (navEntry?.type === 'reload') {
      const target = mode === 'admin' ? '/admin/dashboard' : '/app/dashboard';
      if (location.pathname !== target) {
        navigate(target, { replace: true });
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    let active = true;
    const fetchUnread = async () => {
      try {
        const res = await api.get('/notifications/unread-count');
        if (active) setUnreadCount(res.data?.data?.unreadCount || 0);
      } catch {
        // Ignore transient polling failures
      }
    };
    fetchUnread();
    const onNotifUpdated = () => fetchUnread();
    window.addEventListener('verifiai:notifications-updated', onNotifUpdated);
    const interval = setInterval(fetchUnread, 30000);
    return () => {
      active = false;
      window.removeEventListener('verifiai:notifications-updated', onNotifUpdated);
      clearInterval(interval);
    };
  }, [location.pathname]);

  const toggleNotifDropdown = async () => {
    const next = !notifOpen;
    setNotifOpen(next);
    setProfileOpen(false);
    if (next) {
      try {
        const res = await api.get('/notifications?limit=5');
        setRecentNotifs(res.data?.data || []);
      } catch {
        setRecentNotifs([]);
      }
    }
  };

  const handleMarkRead = async (id) => {
    try {
      await api.patch(`/notifications/${id}/read`);
      setRecentNotifs((prev) => prev.map((n) => (n.id === id ? { ...n, isRead: true } : n)));
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch {
      // Ignore transient failures
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await api.patch('/notifications/read-all');
      setRecentNotifs((prev) => prev.map((n) => ({ ...n, isRead: true })));
      setUnreadCount(0);
    } catch {
      // Ignore transient failures
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const segments = location.pathname.split('/').filter(Boolean);

  return (
    <div className="h-screen overflow-hidden flex bg-canvas text-textPrimary">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col h-screen shrink-0 bg-navy text-slate-200 border-r border-slate-800 transition-all duration-200 ${
          collapsed ? 'w-20' : 'w-64'
        }`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-slate-800">
          <Link to="/" className="flex items-center text-white font-semibold overflow-hidden">
            <span className="truncate tracking-tight">{collapsed ? 'V' : APP_CONFIG.appName}</span>
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="p-1.5 rounded-md text-slate-400 hover:text-white hover:bg-slate-800"
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        <nav className="flex-1 py-4 px-2.5 space-y-5 overflow-y-auto no-scrollbar" aria-label="Workspace navigation">
          {sections.map((section) => (
            <div key={section.title}>
              {!collapsed && (
                <div className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  {section.title}
                </div>
              )}
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      className={({ isActive }) => {
                        const active =
                          isActive ||
                          (item.to === '/app/analyze' && location.pathname.startsWith('/app/results/'));
                        return `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                          active
                            ? 'bg-primary text-white shadow-sm'
                            : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                        }`;
                      }}
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {isAdmin && (
          <div className="p-3 border-t border-slate-800">
            <Link
              to={mode === 'admin' ? '/app/dashboard' : '/admin/dashboard'}
              className="flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 text-slate-200 hover:bg-slate-700 border border-slate-700"
            >
              {!collapsed
                ? mode === 'admin'
                  ? 'Switch to User Workspace'
                  : 'Switch to Admin CRM'
                : mode === 'admin'
                ? 'User'
                : 'Admin'}
            </Link>
          </div>
        )}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-64 max-w-full bg-navy text-slate-200 flex flex-col z-10">
            <div className="h-16 px-4 flex items-center justify-between border-b border-slate-800">
              <span className="font-semibold text-white">
                {APP_CONFIG.appName}
              </span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation"
                className="p-1.5 text-slate-400 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <nav className="flex-1 py-4 px-2.5 space-y-4 overflow-y-auto">
              {sections.map((section) => (
                <div key={section.title}>
                  <div className="px-3 mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                    {section.title}
                  </div>
                  <div className="space-y-0.5">
                    {section.items.map((item) => {
                      const Icon = item.icon;
                      return (
                        <NavLink
                          key={item.to}
                          to={item.to}
                          onClick={() => setMobileOpen(false)}
                          className={({ isActive }) => {
                            const active =
                              isActive ||
                              (item.to === '/app/analyze' && location.pathname.startsWith('/app/results/'));
                            return `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium ${
                              active
                                ? 'bg-primary text-white'
                                : 'text-slate-300 hover:bg-slate-800'
                            }`;
                          }}
                        >
                          <Icon className="w-4 h-4 shrink-0" />
                          <span>{item.label}</span>
                        </NavLink>
                      );
                    })}
                  </div>
                </div>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div
        data-scroll-container="true"
        className="flex-1 flex flex-col min-w-0 h-screen overflow-y-auto overflow-x-hidden stable-scroll"
      >
        <header className="h-16 bg-white border-b border-borderSubtle px-4 sm:px-6 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="lg:hidden p-2 rounded-lg text-textSecondary hover:bg-slate-100"
            >
              <Menu className="w-5 h-5" />
            </button>
            <nav aria-label="Breadcrumb" className="hidden sm:flex items-center gap-1.5 text-xs text-textSecondary">
              <span className="px-2 py-0.5 rounded bg-slate-100 font-semibold text-navy capitalize">
                {mode}
              </span>
              {segments.slice(1).map((seg, i) => (
                <React.Fragment key={i}>
                  <span className="text-slate-400">/</span>
                  <span className="capitalize font-medium text-textSecondary">
                    {seg.replace(/-/g, ' ')}
                  </span>
                </React.Fragment>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-3 relative">
            <Link
              to="/app/help"
              title="Help Center"
              aria-label="Help Center"
              className="p-2 rounded-lg text-textSecondary hover:bg-slate-100 hover:text-navy"
            >
              <HelpCircle className="w-5 h-5" />
            </Link>
            {/* Notification Dropdown */}
            <div className="relative">
              <button
                type="button"
                onClick={toggleNotifDropdown}
                aria-label="Notifications"
                className="relative p-2 rounded-lg text-textSecondary hover:bg-slate-100"
              >
                <Bell className="w-5 h-5" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 min-w-[16px] h-4 px-1 rounded-full bg-danger text-white text-[10px] font-semibold flex items-center justify-center">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-white border border-borderSubtle rounded-xl shadow-lg p-3 z-50">
                  <div className="flex items-center justify-between pb-2 border-b border-borderSubtle">
                    <span className="text-sm font-semibold text-navy">Notifications</span>
                    <div className="flex items-center gap-2.5">
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={handleMarkAllRead}
                          className="text-xs text-textSecondary hover:text-navy font-medium"
                        >
                          Mark all read
                        </button>
                      )}
                      <Link
                        to="/app/notifications"
                        onClick={() => setNotifOpen(false)}
                        className="text-xs text-primary hover:underline"
                      >
                        View all
                      </Link>
                    </div>
                  </div>
                  <div className="divide-y divide-borderSubtle max-h-64 overflow-y-auto">
                    {recentNotifs.length === 0 ? (
                      <p className="py-4 text-xs text-textSecondary text-center">No notifications</p>
                    ) : (
                      recentNotifs.map((n) => (
                        <div key={n.id} className="py-2.5 text-xs flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="font-medium text-navy flex items-center gap-1.5">
                              {!n.isRead && <span className="w-1.5 h-1.5 rounded-full bg-primary shrink-0" />}
                              <span className="truncate">{n.title}</span>
                            </div>
                            <div className="text-textSecondary mt-0.5">{n.message}</div>
                          </div>
                          {!n.isRead && (
                            <button
                              type="button"
                              onClick={() => handleMarkRead(n.id)}
                              className="shrink-0 text-[11px] font-medium text-primary hover:underline"
                            >
                              Mark read
                            </button>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Profile Dropdown */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setProfileOpen(!profileOpen);
                  setNotifOpen(false);
                }}
                className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg border border-borderSubtle hover:bg-slate-50 text-sm"
              >
                <div className="w-7 h-7 rounded-full bg-primary/10 text-primary font-semibold flex items-center justify-center text-xs">
                  {(user?.fullName || 'U').charAt(0).toUpperCase()}
                </div>
                <span className="hidden sm:inline font-medium text-navy max-w-[140px] truncate">
                  {user?.fullName || 'User'}
                </span>
              </button>
              {profileOpen && (
                <div className="absolute right-0 mt-2 w-56 bg-white border border-borderSubtle rounded-xl shadow-lg py-1.5 z-50 text-sm">
                  <div className="px-3.5 py-2.5 border-b border-borderSubtle">
                    <div className="font-medium text-navy truncate">{user?.fullName}</div>
                    <div className="text-xs text-textSecondary truncate">{user?.email}</div>
                    <span className="inline-block mt-1 px-2 py-0.5 text-[10px] font-semibold uppercase rounded bg-slate-100 text-navy">
                      {user?.role}
                    </span>
                  </div>
                  <Link
                    to="/app/profile"
                    onClick={() => setProfileOpen(false)}
                    className="block px-3.5 py-2 hover:bg-slate-50"
                  >
                    Profile
                  </Link>
                  <Link
                    to="/app/settings"
                    onClick={() => setProfileOpen(false)}
                    className="block px-3.5 py-2 hover:bg-slate-50"
                  >
                    Settings
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="w-full text-left px-3.5 py-2 text-danger hover:bg-red-50 flex items-center gap-2"
                  >
                    <LogOut className="w-4 h-4" /> Logout
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
