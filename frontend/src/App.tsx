import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AuthProvider } from './context/AuthContext';
import { ProtectedRoute } from './components/ProtectedRoute';
import { ErrorBoundary } from './components/ErrorBoundary';
import { DashboardLayout } from './layouts/DashboardLayout';
import { PageSkeleton } from './components/PageSkeleton';
import { pageLoaders } from './utils/routePrefetch';

// Code-split pages on-demand for lightning-fast initial load times
const LoginPage = lazy(() => pageLoaders['/login']().then(m => ({ default: m.LoginPage })));
const DashboardPage = lazy(() => pageLoaders['/']().then(m => ({ default: m.DashboardPage })));
const TransactionsPage = lazy(() => pageLoaders['/transactions']().then(m => ({ default: m.TransactionsPage })));
const BudgetsPage = lazy(() => pageLoaders['/budgets']().then(m => ({ default: m.BudgetsPage })));
const PlanningPage = lazy(() => pageLoaders['/planning']().then(m => ({ default: m.PlanningPage })));
const AnalyticsPage = lazy(() => pageLoaders['/analytics']().then(m => ({ default: m.AnalyticsPage })));
const InsightsPage = lazy(() => pageLoaders['/insights']().then(m => ({ default: m.InsightsPage })));
const AssistantPage = lazy(() => pageLoaders['/assistant']().then(m => ({ default: m.AssistantPage })));
const ReportsPage = lazy(() => pageLoaders['/reports']().then(m => ({ default: m.ReportsPage })));
const SettingsPage = lazy(() => pageLoaders['/settings']().then(m => ({ default: m.SettingsPage })));

export const App: React.FC = () => {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <ErrorBoundary>
            <BrowserRouter>
              <Suspense fallback={<div className="min-h-screen surface-60 p-8"><PageSkeleton /></div>}>
                <Routes>
                  {/* Public Authentication Route */}
                  <Route path="/login" element={<LoginPage />} />

                  {/* Protected Routes */}
                  <Route element={<ProtectedRoute />}>
                    <Route element={<DashboardLayout />}>
                      <Route path="/" element={<DashboardPage />} />
                      <Route path="/dashboard" element={<Navigate to="/" replace />} />
                      <Route path="/transactions" element={<TransactionsPage />} />
                      <Route path="/budgets" element={<BudgetsPage />} />
                      <Route path="/planning" element={<PlanningPage />} />
                      <Route path="/analytics" element={<AnalyticsPage />} />
                      <Route path="/insights" element={<InsightsPage />} />
                      <Route path="/assistant" element={<AssistantPage />} />
                      <Route path="/reports" element={<ReportsPage />} />
                      <Route path="/settings" element={<SettingsPage />} />
                    </Route>
                  </Route>

                  {/* Fallback */}
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Suspense>
            </BrowserRouter>
          </ErrorBoundary>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
};

export default App;
