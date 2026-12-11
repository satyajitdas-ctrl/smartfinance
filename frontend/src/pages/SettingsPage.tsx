import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  User,
  Cpu,
  IndianRupee,
  Bot,
  CheckCircle2,
  Sun,
  Moon,
  Monitor,
  RefreshCw,
  LogOut,
  Palette
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { clearApiCache } from '../services/api';

export const SettingsPage: React.FC = () => {
  const { user, logout } = useAuth();
  const { preference, setTheme } = useTheme();
  const toast = useToast();
  const navigate = useNavigate();

  const handleClearCache = () => {
    clearApiCache();
    toast.success('In-memory API cache cleared. Fresh data will load on next view.');
  };

  const handleSwitchAccount = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">Settings & Configurations</h2>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Manage your user profile, currency preferences, and AI/ML model parameters
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        {/* User Profile Card */}
        <div className="rounded-2xl surface-30 accent-10-define p-6 backdrop-blur-md hover-lift">
          <div className="flex items-center gap-2.5 text-brand-600 dark:text-brand-400 mb-4">
            <User className="h-5 w-5" />
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-900 dark:text-white">User Profile</h3>
          </div>

          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Full Name</label>
              <input
                type="text"
                disabled
                value={user?.name || 'Satyajit Das'}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-300"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Email Address</label>
              <input
                type="email"
                disabled
                value={user?.email || 'satyajit@example.com'}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-300"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Base Currency</label>
              <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-xs text-emerald-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-emerald-400 font-semibold">
                <IndianRupee className="h-4 w-4" />
                <span>INR (₹) — Indian Rupee (Default)</span>
              </div>
            </div>
          </div>
        </div>

        {/* AI & ML Architecture Configuration */}
        <div className="rounded-2xl surface-30 p-6 backdrop-blur-md hover-lift">
          <div className="flex items-center gap-2.5 text-indigo-600 dark:text-indigo-400 mb-4">
            <Cpu className="h-5 w-5" />
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-900 dark:text-white">
              AI & Machine Learning Engine
            </h3>
          </div>

          <div className="space-y-4">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-bold text-slate-900 dark:text-white">Expense Categorizer Model</span>
                <span className="flex items-center gap-1 rounded bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-3 w-3" /> TF-IDF + Logistic Regression
                </span>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Trained on synthetic Indian financial merchant datasets. Auto-predicts categories on input.
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-bold text-slate-900 dark:text-white">Anomaly Detection Engine</span>
                <span className="flex items-center gap-1 rounded bg-brand-500/15 px-2 py-0.5 text-[10px] font-bold text-brand-600 dark:text-brand-400">
                  <CheckCircle2 className="h-3 w-3" /> Isolation Forest
                </span>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Flags statistical anomalies without falsely labeling transactions as fraud.
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-bold text-slate-900 dark:text-white">AI Assistant Provider</span>
                <span className="flex items-center gap-1 rounded bg-indigo-500/15 px-2 py-0.5 text-[10px] font-bold text-indigo-600 dark:text-indigo-400">
                  <Bot className="h-3 w-3" /> Configurable / Rule-based Fallback
                </span>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Supports Gemini / OpenAI / Groq with 100% deterministic local calculation fallback.
              </p>
            </div>
          </div>
        </div>

        {/* Appearance & Theme Preferences */}
        <div className="rounded-2xl surface-30 p-6 backdrop-blur-md hover-lift">
          <div className="flex items-center gap-2.5 text-amber-600 dark:text-amber-400 mb-4">
            <Palette className="h-5 w-5" />
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-900 dark:text-white">
              Appearance & Theme
            </h3>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
            Choose your preferred visual workspace mode. Your preference is persisted automatically.
          </p>

          <div className="grid grid-cols-3 gap-2.5">
            <button
              type="button"
              onClick={() => {
                setTheme('light');
                toast.info('Switched to Light Mode');
              }}
              className={`hover-chip flex min-h-[44px] items-center justify-center gap-2 rounded-full border p-3 text-xs font-bold ${
                preference === 'light'
                  ? 'border-brand-500 bg-brand-50 text-brand-700 shadow-sm ring-1 ring-brand-500/40 dark:bg-brand-500/15 dark:text-brand-300'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400 dark:hover:text-white'
              }`}
            >
              <Sun className="h-4 w-4 text-amber-500" />
              <span>Light</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setTheme('dark');
                toast.info('Switched to Dark Mode');
              }}
              className={`hover-chip flex min-h-[44px] items-center justify-center gap-2 rounded-full border p-3 text-xs font-bold ${
                preference === 'dark'
                  ? 'border-brand-500 bg-brand-500/15 text-brand-700 dark:text-brand-300 shadow-sm ring-1 ring-brand-500/40'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400 dark:hover:text-white'
              }`}
            >
              <Moon className="h-4 w-4 text-indigo-500 dark:text-indigo-400" />
              <span>Dark</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setTheme('system');
                toast.info('Synced with OS System Theme');
              }}
              className={`hover-chip flex min-h-[44px] items-center justify-center gap-2 rounded-full border p-3 text-xs font-bold ${
                preference === 'system'
                  ? 'border-brand-500 bg-brand-50 text-brand-700 shadow-sm ring-1 ring-brand-500/40 dark:bg-brand-500/15 dark:text-brand-300'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400 dark:hover:text-white'
              }`}
            >
              <Monitor className="h-4 w-4 text-emerald-500 dark:text-emerald-400" />
              <span>System</span>
            </button>
          </div>
        </div>

        {/* Workspace Controls & Cache */}
        <div className="rounded-2xl surface-30 p-6 backdrop-blur-md hover-lift">
          <div className="flex items-center gap-2.5 text-emerald-600 dark:text-emerald-400 mb-4">
            <RefreshCw className="h-5 w-5" />
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-900 dark:text-white">
              Workspace Controls
            </h3>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
            Manage client-side SWR response caching or switch to another personal or UAT account.
          </p>

          <div className="flex flex-col sm:flex-row gap-3">
            <button
              type="button"
              onClick={handleClearCache}
              className="hover-chip flex min-h-[42px] flex-1 items-center justify-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-5 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Clear API Cache</span>
            </button>

            <button
              type="button"
              onClick={handleSwitchAccount}
              className="hover-chip flex min-h-[42px] flex-1 items-center justify-center gap-2 rounded-full border border-rose-500/30 bg-rose-500/10 px-5 py-2.5 text-xs font-semibold text-rose-600 hover:bg-rose-500/20 dark:text-rose-400"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Switch / Sign Out</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
