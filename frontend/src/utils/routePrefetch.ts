import { prefetchRouteData } from '../services/api';

type ModuleLoader = () => Promise<unknown>;

export const pageLoaders = {
  '/login': () => import('../pages/LoginPage'),
  '/': () => import('../pages/DashboardPage'),
  '/transactions': () => import('../pages/TransactionsPage'),
  '/budgets': () => import('../pages/BudgetsPage'),
  '/planning': () => import('../pages/PlanningPage'),
  '/analytics': () => import('../pages/AnalyticsPage'),
  '/insights': () => import('../pages/InsightsPage'),
  '/assistant': () => import('../pages/AssistantPage'),
  '/reports': () => import('../pages/ReportsPage'),
  '/settings': () => import('../pages/SettingsPage'),
} as const satisfies Record<string, ModuleLoader>;

const prefetchedChunks = new Set<string>();

/** Preloads both the lazy JS route chunk and its API data on hover/focus/idle. */
export const prefetchRoute = (path: string): void => {
  const normalized = path === '/dashboard' ? '/' : path;
  const loader = (pageLoaders as Record<string, ModuleLoader>)[normalized];
  if (loader && !prefetchedChunks.has(normalized)) {
    prefetchedChunks.add(normalized);
    loader().catch(() => {
      prefetchedChunks.delete(normalized);
    });
  }
  prefetchRouteData(normalized);
};
