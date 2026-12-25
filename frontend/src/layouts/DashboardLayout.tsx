import React, { useState, useEffect, useCallback, useMemo, Suspense } from 'react';
import { NavLink, Outlet, useNavigate, useLocation } from 'react-router-dom';
import { PageSkeleton } from '../components/PageSkeleton';
import { NotificationDrawer } from '../components/NotificationDrawer';
import {
  LayoutDashboard,
  Receipt,
  PieChart,
  Target,
  TrendingUp,
  Sparkles,
  Bot,
  FileSpreadsheet,
  Settings,
  LogOut,
  Menu,
  X,
  ShieldCheck,
  Activity,
  IndianRupee,
  Bell,
  ChevronRight,
  Sun,
  Moon
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { checkHealth, apiClient, getLiveAlerts, bootstrapWorkspace, type AlertItem } from '../services/api';
import { prefetchRoute } from '../utils/routePrefetch';
import type { SystemHealth } from '../types';

export const DashboardLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [alertsLoading, setAlertsLoading] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const readStorageKey = `finwise_read_alerts_${user?.id ?? 'default'}`;
  const [readIds, setReadIds] = useState<Set<string>>(() => {
    try {
      const saved = localStorage.getItem(`finwise_read_alerts_${user?.id ?? 'default'}`);
      return saved ? new Set(JSON.parse(saved)) : new Set();
    } catch {
      return new Set();
    }
  });

  const fetchAlerts = useCallback(async () => {
    try {
      setAlertsLoading(true);
      const res = await getLiveAlerts();
      setAlerts(res.alerts || []);
    } catch (err) {
      console.warn('Alerts fetch notice:', err);
    } finally {
      setAlertsLoading(false);
    }
  }, []);

  const persistReadIds = useCallback(
    (next: Set<string>) => {
      setReadIds(next);
      try {
        localStorage.setItem(readStorageKey, JSON.stringify(Array.from(next)));
      } catch {
        // Ignore storage quota errors
      }
    },
    [readStorageKey]
  );

  const handleMarkRead = useCallback(
    (id: string) => {
      const next = new Set(readIds);
      next.add(id);
      persistReadIds(next);
    },
    [readIds, persistReadIds]
  );

  const handleMarkAllRead = useCallback(() => {
    const next = new Set(readIds);
    alerts.forEach((a) => next.add(a.id));
    persistReadIds(next);
  }, [alerts, readIds, persistReadIds]);

  const unreadAlerts = useMemo(
    () => alerts.filter((a) => !readIds.has(a.id)),
    [alerts, readIds]
  );
  const hasUnreadCritical = useMemo(
    () => unreadAlerts.some((a) => a.severity === 'critical'),
    [unreadAlerts]
  );

  useEffect(() => {
    // Hydrate all core route caches in 1 single backend call before secondary effects fire
    bootstrapWorkspace().finally(() => {
      checkHealth()
        .then(setHealth)
        .catch((err) => console.warn('Health check failed:', err));
      fetchAlerts();
    });

    const onDataUpdated = () => {
      fetchAlerts();
    };
    window.addEventListener('finwise:data-updated', onDataUpdated);

    // Warm secondary JS chunks after initial paint
    const warmTimer = window.setTimeout(() => {
      ['/transactions', '/budgets', '/planning', '/insights', '/analytics'].forEach(prefetchRoute);
    }, 300);

    // Keep Render free-tier backend warm while the app tab stays open
    const keepWarmTimer = window.setInterval(() => {
      apiClient.get('/health').catch(() => undefined);
    }, 10 * 60 * 1000);

    return () => {
      window.removeEventListener('finwise:data-updated', onDataUpdated);
      window.clearTimeout(warmTimer);
      window.clearInterval(keepWarmTimer);
    };
  }, [fetchAlerts]);

  // Hick's & Miller's Law: Group 8 navigation destinations into 3 scannable clusters (2-3 items each)
  const navGroups = [
    {
      label: 'Core Ledger',
      items: [
        { name: 'Dashboard', path: '/', icon: LayoutDashboard },
        { name: 'Transactions', path: '/transactions', icon: Receipt },
        { name: 'Budgets', path: '/budgets', icon: PieChart },
        { name: 'Goals & Bills', path: '/planning', icon: Target },
      ],
    },
    {
      label: 'AI & Analytics',
      items: [
        { name: 'Spending Analytics', path: '/analytics', icon: TrendingUp },
        { name: 'AI Insights', path: '/insights', icon: Sparkles },
        { name: 'AI Finance Assistant', path: '/assistant', icon: Bot },
      ],
    },
    {
      label: 'Workspace',
      items: [
        { name: 'Reports & Import', path: '/reports', icon: FileSpreadsheet },
        { name: 'Settings & Profile', path: '/settings', icon: Settings },
      ],
    },
  ];

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="flex h-screen w-full overflow-hidden surface-60 text-slate-900 dark:text-slate-100 transition-colors duration-300 ease-out">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/70 backdrop-blur-sm lg:hidden animate-backdrop-in"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar — 30% Elevated Surface */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-slate-200/90 bg-white/95 dark:border-slate-800/80 dark:bg-slate-900/95 backdrop-blur-md transition-transform duration-300 ease-in-out lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand header */}
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-slate-200 dark:border-slate-800/80 px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-tr from-brand-600 to-indigo-400 shadow-lg shadow-brand-500/20">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">FinWise</span>
                <span className="rounded bg-brand-500/20 px-1.5 py-0.5 text-xs font-semibold text-brand-500 dark:text-brand-400">AI</span>
              </div>
              <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">Intelligent Personal Finance</p>
            </div>
          </div>
          <button
            onClick={() => setSidebarOpen(false)}
            className="rounded-full p-1.5 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Links — Hick's & Miller's Law Chunking + Fitts's Law Targets */}
        <nav className="flex-1 space-y-5 overflow-y-auto px-4 py-5">
          {navGroups.map((group) => (
            <div key={group.label} className="space-y-1">
              <p className="px-3 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-400 dark:text-slate-500">
                {group.label}
              </p>
              {group.items.map((item) => {
                const Icon = item.icon;
                const isActive = location.pathname === item.path;
                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    onMouseEnter={() => prefetchRoute(item.path)}
                    onFocus={() => prefetchRoute(item.path)}
                    onClick={() => setSidebarOpen(false)}
                    className={`group flex min-h-[42px] items-center justify-between rounded-2xl px-3.5 py-2.5 text-sm font-medium transition-all duration-200 ${
                      isActive
                        ? 'bg-brand-600 text-white shadow-md shadow-brand-600/30'
                        : 'text-slate-600 hover:translate-x-1 hover:bg-slate-100/90 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800/80 dark:hover:text-white'
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <Icon
                        className={`h-4 w-4 transition-transform duration-200 group-hover:scale-110 ${
                          isActive
                            ? 'text-white'
                            : 'text-slate-400 group-hover:text-brand-600 dark:text-slate-400 dark:group-hover:text-brand-400'
                        }`}
                      />
                      <span>{item.name}</span>
                    </div>
                    <ChevronRight
                      className={`h-4 w-4 transition-all duration-200 ${
                        isActive
                          ? 'text-white/90 translate-x-0 opacity-100'
                          : 'text-brand-500 -translate-x-1 opacity-0 group-hover:translate-x-0 group-hover:opacity-70'
                      }`}
                    />
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        {/* User Card & Logout Footer */}
        <div className="border-t border-slate-200 dark:border-slate-800/80 p-4">
          <div className="mb-3 flex items-center justify-between rounded-xl bg-slate-100 dark:bg-slate-800/50 p-3">
            <div className="flex items-center gap-2.5 overflow-hidden">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-500/20 font-semibold text-brand-600 dark:text-brand-400">
                {user?.name ? user.name[0].toUpperCase() : 'U'}
              </div>
              <div className="overflow-hidden">
                <p className="truncate text-xs font-semibold text-slate-900 dark:text-white">{user?.name || 'User'}</p>
                <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">{user?.email || 'user@finwise.ai'}</p>
              </div>
            </div>
            <span className="flex h-2 w-2 rounded-full bg-emerald-500" title="Online" />
          </div>

          <button
            onClick={handleLogout}
            className="hover-chip flex w-full min-h-[40px] items-center justify-center gap-2 rounded-full border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900/60 px-4 py-2 text-xs font-medium text-slate-600 dark:text-slate-300 hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-500"
          >
            <LogOut className="h-4 w-4" />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* Main Container */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Top Header */}
        <header className="flex h-16 shrink-0 items-center justify-between border-b border-slate-200 bg-white/80 dark:border-slate-800/80 dark:bg-slate-900/60 px-4 sm:px-6 backdrop-blur-md">
          <div className="flex items-center gap-4">
            <button
              onClick={() => setSidebarOpen(true)}
              className="rounded-full p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:block">
              <h1 className="text-sm font-semibold text-slate-900 dark:text-slate-200">
                FinWise AI Workspace
              </h1>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Autonomous Financial Analytics & Machine Learning Core
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            {/* Actionable Notifications Bell */}
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="hover-chip relative flex min-h-[38px] items-center justify-center rounded-full border border-slate-200 bg-slate-100 px-3 py-1.5 text-slate-700 shadow-sm hover:bg-slate-200 dark:border-slate-800 dark:bg-slate-800/60 dark:text-slate-200 dark:hover:border-brand-500/40 dark:hover:text-white"
              title="Open Budget & Anomaly Alerts"
              aria-label="Open notifications"
            >
              <Bell className="h-4 w-4" />
              {unreadAlerts.length > 0 && (
                <span
                  className={`ml-1.5 inline-flex h-4 min-w-[16px] items-center justify-center rounded-full px-1 text-[10px] font-bold text-white ${
                    hasUnreadCritical ? 'bg-rose-500' : 'bg-amber-500'
                  }`}
                >
                  {unreadAlerts.length}
                </span>
              )}
            </button>

            {/* Theme Toggle Button */}
            <button
              onClick={toggleTheme}
              className="group hover-chip flex min-h-[38px] items-center gap-1.5 rounded-full border border-slate-200 bg-slate-100 hover:bg-slate-200 text-slate-700 dark:border-slate-800 dark:bg-slate-800/60 dark:text-slate-300 dark:hover:text-white dark:hover:border-brand-500/40 px-3.5 py-1.5 text-xs font-semibold shadow-sm"
              title={isDark ? 'Switch to Light Theme' : 'Switch to Dark Theme'}
              aria-label="Toggle theme"
            >
              {isDark ? (
                <>
                  <Sun className="h-4 w-4 text-amber-400 transition-transform duration-300 group-hover:rotate-90" />
                  <span className="hidden sm:inline">Light</span>
                </>
              ) : (
                <>
                  <Moon className="h-4 w-4 text-brand-600 transition-transform duration-300 group-hover:-rotate-12" />
                  <span className="hidden sm:inline">Dark</span>
                </>
              )}
            </button>

            {/* Currency pill */}
            <div className="flex min-h-[38px] items-center gap-1.5 rounded-full border border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-slate-800/50 px-3 py-1 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
              <IndianRupee className="h-3.5 w-3.5" />
              <span>INR (₹)</span>
            </div>

            {/* Backend connection status */}
            <div className="hidden md:flex min-h-[38px] items-center gap-1.5 rounded-full border border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-slate-800/50 px-3 py-1 text-xs text-slate-600 dark:text-slate-300">
              <Activity className="h-3.5 w-3.5 text-emerald-500 animate-pulse" />
              <span>API: {health?.status === 'healthy' ? 'Connected' : 'Checking...'}</span>
            </div>

            {/* Quick action button — 10% Accent Von Restorff Focus + Fitts's Law target */}
            <button
              onClick={() => navigate('/transactions?new=1')}
              className="hover-cta flex min-h-[38px] items-center gap-1.5 rounded-full bg-brand-600 px-4 py-1.5 text-xs font-semibold text-white shadow-md shadow-brand-600/25 hover:bg-brand-500"
            >
              <span>+ Add Transaction</span>
            </button>

            {/* User Profile Avatar Pill */}
            <div
              onClick={() => navigate('/settings')}
              className="hover-chip flex min-h-[38px] items-center gap-2 rounded-full border border-slate-200 bg-slate-100 hover:border-brand-500/40 dark:border-slate-800 dark:bg-slate-800/50 dark:hover:border-brand-500/40 px-3 py-1 text-xs text-slate-700 dark:text-slate-300 cursor-pointer"
              title="View Profile & Settings"
            >
              <div className="flex h-6 w-6 items-center justify-center rounded-full bg-gradient-to-tr from-brand-600 to-indigo-500 text-[11px] font-bold text-white shadow-sm">
                {user?.name ? user.name[0].toUpperCase() : 'U'}
              </div>
              <span className="hidden md:inline font-medium text-slate-800 dark:text-slate-200">
                {user?.name ? user.name.split(' ')[0] : 'User'}
              </span>
            </div>
          </div>
        </header>

        {/* Main Content Area */}
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">
          <div key={location.pathname} className="mx-auto max-w-7xl animate-fade-in">
            <Suspense fallback={<PageSkeleton />}>
              <Outlet />
            </Suspense>
          </div>
        </main>
      </div>
      {/* Slide-over Actionable Alerts Drawer */}
      <NotificationDrawer
        isOpen={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        alerts={alerts}
        readIds={readIds}
        loading={alertsLoading}
        onMarkRead={handleMarkRead}
        onMarkAllRead={handleMarkAllRead}
        onRefresh={fetchAlerts}
      />
    </div>
  );
};
