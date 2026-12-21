import React, { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  Bell,
  Check,
  CheckCheck,
  ExternalLink,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import { reviewAnomaly, type AlertItem } from '../services/api';
import { useToast } from '../context/ToastContext';

interface NotificationDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  alerts: AlertItem[];
  readIds: Set<string>;
  loading: boolean;
  onMarkRead: (id: string) => void;
  onMarkAllRead: () => void;
  onRefresh: () => void;
}

type FilterTab = 'all' | 'budgets' | 'anomalies';

export const NotificationDrawer: React.FC<NotificationDrawerProps> = ({
  isOpen,
  onClose,
  alerts,
  readIds,
  loading,
  onMarkRead,
  onMarkAllRead,
  onRefresh,
}) => {
  const navigate = useNavigate();
  const toast = useToast();
  const [filter, setFilter] = useState<FilterTab>('all');
  const [verifyingId, setVerifyingId] = useState<number | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  const counts = useMemo(() => {
    const budgets = alerts.filter((a) => a.type !== 'anomaly_flag').length;
    const anomalies = alerts.filter((a) => a.type === 'anomaly_flag').length;
    const unread = alerts.filter((a) => !readIds.has(a.id)).length;
    return { all: alerts.length, budgets, anomalies, unread };
  }, [alerts, readIds]);

  const filteredAlerts = useMemo(() => {
    if (filter === 'budgets') return alerts.filter((a) => a.type !== 'anomaly_flag');
    if (filter === 'anomalies') return alerts.filter((a) => a.type === 'anomaly_flag');
    return alerts;
  }, [alerts, filter]);

  const handleOpenRoute = (alert: AlertItem) => {
    onMarkRead(alert.id);
    onClose();
    navigate(alert.route);
  };

  const handleVerifyAnomaly = async (alert: AlertItem) => {
    if (!alert.transaction_id) return;
    try {
      setVerifyingId(alert.transaction_id);
      await reviewAnomaly(alert.transaction_id, 'confirmed_ok');
      onMarkRead(alert.id);
      toast.success('Outlier marked Verified OK');
      onRefresh();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to verify anomaly');
    } finally {
      setVerifyingId(null);
    }
  };

  if (!isOpen) return null;

  return createPortal(
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/50 backdrop-blur-sm animate-fade-in">
      {/* Clickable backdrop */}
      <div className="flex-1" onClick={onClose} aria-hidden="true" />

      {/* Slide-over drawer panel */}
      <aside
        role="dialog"
        aria-label="Live Financial Alerts Drawer"
        className="flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white/95 shadow-2xl backdrop-blur-xl dark:border-slate-800 dark:bg-slate-900/95"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-500/15 text-brand-600 dark:text-brand-400">
              <Bell className="h-4 w-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                  Actionable Alerts
                </h2>
                {counts.unread > 0 && (
                  <span className="rounded-full bg-rose-500/15 px-2 py-0.5 text-[10px] font-bold text-rose-600 dark:text-rose-400">
                    {counts.unread} unread
                  </span>
                )}
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                80%/100% budget thresholds &amp; ML outlier flags
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onRefresh}
              disabled={loading}
              className="hover-chip rounded-full p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-50 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
              title="Refresh alerts"
              aria-label="Refresh alerts"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            <button
              type="button"
              onClick={onClose}
              className="hover-chip rounded-full p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
              aria-label="Close notifications"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Filter bar + Mark all read */}
        <div className="flex items-center justify-between gap-2 border-b border-slate-200/80 px-5 py-3 dark:border-slate-800/80">
          <div className="flex items-center gap-1.5">
            {(
              [
                { key: 'all', label: `All (${counts.all})` },
                { key: 'budgets', label: `Budgets (${counts.budgets})` },
                { key: 'anomalies', label: `Anomalies (${counts.anomalies})` },
              ] as const
            ).map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => setFilter(tab.key)}
                className={`rounded-full px-3 py-1 text-[11px] font-semibold transition-all ${
                  filter === tab.key
                    ? 'bg-brand-600 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {counts.unread > 0 && (
            <button
              type="button"
              onClick={onMarkAllRead}
              className="inline-flex items-center gap-1 text-[11px] font-semibold text-brand-600 hover:text-brand-500 dark:text-brand-400"
            >
              <CheckCheck className="h-3.5 w-3.5" />
              <span>Mark all read</span>
            </button>
          )}
        </div>

        {/* Alerts list */}
        <div className="flex-1 space-y-3 overflow-y-auto p-5">
          {filteredAlerts.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-slate-50/70 px-6 py-12 text-center dark:border-slate-800 dark:bg-slate-900/40">
              <Sparkles className="mb-2.5 h-8 w-8 text-emerald-500" />
              <p className="text-sm font-bold text-slate-900 dark:text-white">
                All Clear in This View
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                No active budget threshold breaches or unreviewed outlier alerts match this filter.
              </p>
            </div>
          ) : (
            filteredAlerts.map((alert) => {
              const isRead = readIds.has(alert.id);
              const isCritical = alert.severity === 'critical';
              const isAnomaly = alert.type === 'anomaly_flag';
              const pct = alert.percentage !== undefined ? Math.min(100, Math.round(alert.percentage)) : null;

              return (
                <div
                  key={alert.id}
                  className={`rounded-2xl border p-4 transition-all ${
                    isRead
                      ? 'border-slate-200/70 bg-slate-50/60 opacity-75 dark:border-slate-800/70 dark:bg-slate-900/40'
                      : isCritical
                      ? 'border-rose-500/35 bg-rose-500/5 shadow-sm dark:border-rose-500/30 dark:bg-rose-500/10'
                      : 'border-amber-500/35 bg-amber-500/5 shadow-sm dark:border-amber-500/30 dark:bg-amber-500/10'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5">
                      <div
                        className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ${
                          isCritical
                            ? 'bg-rose-500/15 text-rose-600 dark:text-rose-400'
                            : 'bg-amber-500/15 text-amber-600 dark:text-amber-400'
                        }`}
                      >
                        {isAnomaly ? (
                          <ShieldAlert className="h-4 w-4" />
                        ) : (
                          <AlertTriangle className="h-4 w-4" />
                        )}
                      </div>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${
                              isCritical
                                ? 'bg-rose-500/15 text-rose-600 dark:text-rose-400'
                                : 'bg-amber-500/15 text-amber-600 dark:text-amber-400'
                            }`}
                          >
                            {isAnomaly
                              ? 'ML Outlier'
                              : alert.type === 'budget_exceeded'
                              ? '100%+ Exceeded'
                              : alert.type === 'upcoming_bill'
                              ? 'Upcoming Bill'
                              : '80%+ Warning'}
                          </span>
                          <span className="text-[11px] font-medium text-slate-400">
                            {alert.timestamp}
                          </span>
                        </div>
                        <h3 className="mt-1 text-xs font-bold text-slate-900 dark:text-white">
                          {alert.title}
                        </h3>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                          {alert.message}
                        </p>
                      </div>
                    </div>

                    {!isRead && (
                      <button
                        type="button"
                        onClick={() => onMarkRead(alert.id)}
                        className="shrink-0 rounded-full p-1 text-slate-400 hover:bg-slate-200/70 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                        title="Mark as read"
                        aria-label="Mark alert as read"
                      >
                        <Check className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>

                  {pct !== null && (
                    <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                      <div
                        className={`h-full rounded-full ${
                          isCritical ? 'bg-rose-500' : 'bg-amber-500'
                        }`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  )}

                  <div className="mt-3 flex flex-wrap items-center justify-end gap-2">
                    {isAnomaly && alert.transaction_id && (
                      <button
                        type="button"
                        onClick={() => handleVerifyAnomaly(alert)}
                        disabled={verifyingId === alert.transaction_id}
                        className="hover-chip inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-500/20 disabled:opacity-50 dark:text-emerald-300"
                      >
                        <Check className="h-3 w-3" />
                        <span>
                          {verifyingId === alert.transaction_id ? 'Verifying...' : 'Mark Verified'}
                        </span>
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleOpenRoute(alert)}
                      className="hover-chip inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-3 py-1 text-[11px] font-semibold text-slate-700 hover:border-brand-500/40 hover:text-brand-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:text-brand-400"
                    >
                      <span>{alert.action_label}</span>
                      <ExternalLink className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </aside>
    </div>,
    document.body
  );
};
