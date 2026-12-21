import React, { useState, useEffect, useCallback, useRef } from 'react';
import { createPortal } from 'react-dom';
import { useSearchParams } from 'react-router-dom';
import {
  Plus,
  Search,
  X,
  ArrowUpRight,
  ArrowDownRight,
  Trash2,
  Edit2,
  AlertTriangle,
  Calendar,
  Sparkles,
  RefreshCw,
  Database,
  Cpu,
  CheckCircle2,
  MessageSquareText
} from 'lucide-react';
import type { Transaction } from '../types';
import {
  getTransactions,
  createTransaction,
  updateTransaction,
  deleteTransaction,
  seedTransactions,
  predictCategory,
  correctCategory,
  getModelInfo,
  parseUpiSms,
  CategoryPrediction
} from '../services/api';
import { useToast } from '../context/ToastContext';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { useDebounce } from '../hooks/useDebounce';
import { useKeyboardShortcut } from '../hooks/useKeyboardShortcut';
import { formatINR, getApiErrorMessage } from '../utils/formatters';

export const TransactionsPage: React.FC = () => {
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [selectedType, setSelectedType] = useState<'all' | 'income' | 'expense'>('all');

  // Modals state
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingTx, setEditingTx] = useState<Transaction | null>(null);
  const [deleteTargetId, setDeleteTargetId] = useState<number | null>(null);
  const [deleting, setDeleting] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);

  // Form State
  const [formDesc, setFormDesc] = useState('');
  const [formAmount, setFormAmount] = useState('');
  const [formType, setFormType] = useState<'income' | 'expense'>('expense');
  const [formCategory, setFormCategory] = useState('Food');
  const [formDate, setFormDate] = useState(() => new Date().toISOString().split('T')[0]);
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  // ML Categorizer State
  const [mlPrediction, setMlPrediction] = useState<CategoryPrediction | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [correctionFeedback, setCorrectionFeedback] = useState<string | null>(null);
  const [modelTelemetry, setModelTelemetry] = useState<any>(null);
  const [smsText, setSmsText] = useState('');
  const [parsingSms, setParsingSms] = useState(false);

  const handleParseSms = async () => {
    if (!smsText.trim()) return;
    try {
      setParsingSms(true);
      const res = await parseUpiSms(smsText.trim());
      setFormDesc(res.description);
      if (res.amount > 0) setFormAmount(String(res.amount));
      setFormType(res.transaction_type);
      setFormCategory(res.category);
      setFormDate(res.transaction_date);
      toast.success(`Auto-filled from SMS (${res.category}, ${Math.round(res.confidence * 100)}% confidence)`);
    } catch (err: any) {
      toast.error(getApiErrorMessage(err, 'Could not parse SMS alert'));
    } finally {
      setParsingSms(false);
    }
  };

  const categories = [
    'All',
    'Food',
    'Shopping',
    'Transportation',
    'Education',
    'Healthcare',
    'Entertainment',
    'Rent',
    'Bills',
    'Travel',
    'Flights & Rail',
    'Hotels & Stays',
    'Weekend Trips',
    'Investments',
    'Salary',
    'Other',
  ];

  // Auto-open Add Transaction modal when launched from header "+ Add Transaction"
  useEffect(() => {
    if (searchParams.get('new') === '1') {
      setFormDesc('');
      setFormAmount('');
      setFormType('expense');
      setFormCategory('Food');
      setFormDate(new Date().toISOString().split('T')[0]);
      setActionError(null);
      setIsCreateOpen(true);
      searchParams.delete('new');
      setSearchParams(searchParams, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  // Jakob's Law: Press '/' outside form fields to focus transaction search, 'Escape' to close modals
  useKeyboardShortcut(
    '/',
    (e) => {
      e.preventDefault();
      searchInputRef.current?.focus();
    },
    { enabled: !isCreateOpen && !editingTx, ignoreInputs: true }
  );

  useKeyboardShortcut(
    'Escape',
    () => {
      setIsCreateOpen(false);
      setEditingTx(null);
    },
    { enabled: (isCreateOpen || Boolean(editingTx)) && !submitting }
  );

  const debouncedSearch = useDebounce(searchTerm, 250);
  const debouncedDesc = useDebounce(formDesc, 320);

  // Fetch ML Model Info on Mount
  useEffect(() => {
    getModelInfo()
      .then((info) => setModelTelemetry(info))
      .catch((err) => console.log('ML model info unavailable:', err));
  }, []);

  // Fetch transactions from FastAPI backend
  const fetchTxList = useCallback(async () => {
    try {
      setLoading(true);
      const data = await getTransactions({
        search: debouncedSearch || undefined,
        category: selectedCategory !== 'All' ? selectedCategory : undefined,
        transaction_type: selectedType !== 'all' ? selectedType : undefined,
      });
      setTransactions(data);
    } catch (err) {
      console.error('Failed to fetch transactions:', err);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, selectedCategory, selectedType]);

  useEffect(() => {
    fetchTxList();
  }, [fetchTxList]);

  // ML Category Prediction via custom debounced description
  useEffect(() => {
    if (formType !== 'expense' || !debouncedDesc.trim() || debouncedDesc.trim().length < 3) {
      setMlPrediction(null);
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        setPredicting(true);
        const res = await predictCategory(debouncedDesc.trim());
        if (!cancelled) {
          setMlPrediction(res);
          setFormCategory(res.predicted_category);
        }
      } catch (err) {
        console.error('Failed to predict category:', err);
      } finally {
        if (!cancelled) setPredicting(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [debouncedDesc, formType]);

  const handleCategoryChange = async (newCategory: string) => {
    setFormCategory(newCategory);

    // If user changed away from AI predicted category, log correction for model retraining
    if (mlPrediction && mlPrediction.predicted_category !== newCategory && formDesc.trim()) {
      try {
        await correctCategory({
          description: formDesc.trim(),
          original_category: mlPrediction.predicted_category,
          corrected_category: newCategory,
        });
        setCorrectionFeedback(`Feedback recorded: "${formDesc.trim()}" -> ${newCategory}`);
        setTimeout(() => setCorrectionFeedback(null), 4000);
      } catch (err) {
        console.error('Failed to record category correction:', err);
      }
    }
  };

  // Handle Create Transaction
  const handleCreateTx = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formDesc.trim() || !formAmount) return;

    try {
      setSubmitting(true);
      setActionError(null);
      await createTransaction({
        description: formDesc.trim(),
        amount: parseFloat(formAmount),
        transaction_type: formType,
        category: formCategory,
        transaction_date: formDate,
      });
      setIsCreateOpen(false);
      resetForm();
      toast.success('Transaction saved to ledger');
      await fetchTxList();
    } catch (err) {
      setActionError(getApiErrorMessage(err, 'Failed to create transaction'));
    } finally {
      setSubmitting(false);
    }
  };

  // Handle Edit Transaction
  const handleUpdateTx = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingTx || !formDesc.trim() || !formAmount) return;

    try {
      setSubmitting(true);
      setActionError(null);
      await updateTransaction(editingTx.id, {
        description: formDesc.trim(),
        amount: parseFloat(formAmount),
        transaction_type: formType,
        category: formCategory,
        transaction_date: formDate,
      });
      setEditingTx(null);
      resetForm();
      toast.success('Transaction updated');
      await fetchTxList();
    } catch (err) {
      setActionError(getApiErrorMessage(err, 'Failed to update transaction'));
    } finally {
      setSubmitting(false);
    }
  };

  // Handle Delete Transaction
  const confirmDeleteTx = async () => {
    if (deleteTargetId === null) return;
    try {
      setDeleting(true);
      await deleteTransaction(deleteTargetId);
      setTransactions((prev) => prev.filter((t) => t.id !== deleteTargetId));
      setDeleteTargetId(null);
      toast.success('Transaction deleted');
    } catch (err) {
      toast.error(getApiErrorMessage(err, 'Failed to delete transaction'));
    } finally {
      setDeleting(false);
    }
  };

  // Handle Seeding initial transactions
  const handleSeedData = async () => {
    try {
      setLoading(true);
      const seeded = await seedTransactions();
      setTransactions(seeded);
      toast.success('Sample transactions populated!');
    } catch (err) {
      toast.error(getApiErrorMessage(err, 'Failed to seed data'));
    } finally {
      setLoading(false);
    }
  };

  const openEditModal = (tx: Transaction) => {
    setEditingTx(tx);
    setFormDesc(tx.description);
    setFormAmount(String(tx.amount));
    setFormType(tx.transaction_type);
    setFormCategory(tx.category);
    setFormDate(tx.transaction_date);
    setActionError(null);
  };

  const resetForm = () => {
    setFormDesc('');
    setFormAmount('');
    setFormType('expense');
    setFormCategory('Food');
    setFormDate(new Date().toISOString().split('T')[0]);
    setActionError(null);
    setMlPrediction(null);
    setCorrectionFeedback(null);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">Transaction Management</h2>
            {modelTelemetry && (
              <span className="inline-flex items-center gap-1 rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-0.5 text-[11px] font-medium text-purple-700 dark:text-purple-300">
                <Cpu className="h-3 w-3 text-purple-600 dark:text-purple-400" />
                <span>TF-IDF Classifier Active</span>
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            View, add, edit, and filter your financial ledger with automatic ML category inference
          </p>
        </div>

        <div className="flex items-center gap-3">
          {transactions.length === 0 && !loading && (
            <button
              onClick={handleSeedData}
              className="hover-chip flex min-h-[40px] items-center gap-1.5 rounded-full border border-indigo-500/40 bg-indigo-500/10 px-4 py-2 text-xs font-semibold text-indigo-600 dark:text-indigo-300 hover:bg-indigo-500/20"
            >
              <Database className="h-3.5 w-3.5" />
              <span>Seed Sample Data</span>
            </button>
          )}

          <button
            onClick={() => {
              resetForm();
              setIsCreateOpen(true);
            }}
            className="hover-cta flex min-h-[40px] items-center justify-center gap-2 rounded-full bg-brand-600 px-5 py-2 text-xs font-semibold text-white shadow-lg shadow-brand-600/30 hover:bg-brand-500"
          >
            <Plus className="h-4 w-4" />
            <span>New Transaction</span>
          </button>
        </div>
      </div>

      {/* Filter and Search Bar — 30% Surface + Proximity Grouping */}
      <div className="flex flex-col gap-4 rounded-2xl surface-30 p-4 backdrop-blur-md md:flex-row md:items-center md:justify-between">
        {/* Search */}
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400 dark:text-slate-500" />
          <input
            ref={searchInputRef}
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search transactions by description... (Press /)"
            className="w-full min-h-[40px] rounded-xl border border-slate-200 bg-slate-50 text-slate-900 placeholder-slate-400 dark:border-slate-800 dark:bg-slate-950/70 dark:text-white dark:placeholder-slate-500 pl-10 pr-14 py-2 text-xs focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20 transition-all"
          />
          {searchTerm ? (
            <button
              onClick={() => setSearchTerm('')}
              className="absolute right-3 top-1/2 -translate-y-1/2 rounded-md p-0.5 text-slate-400 hover:text-slate-700 dark:hover:text-white"
              aria-label="Clear search"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          ) : (
            <kbd className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 hidden sm:inline-flex items-center rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] font-semibold text-slate-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-500">
              /
            </kbd>
          )}
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-3">
          {/* Type Toggle */}
          <div className="flex rounded-full bg-slate-100 dark:bg-slate-950/80 p-1 border border-slate-200 dark:border-slate-800">
            {(['all', 'income', 'expense'] as const).map((t) => (
              <button
                key={t}
                onClick={() => setSelectedType(t)}
                className={`rounded-full px-3.5 py-1 text-xs font-medium capitalize transition-all ${
                  selectedType === t
                    ? 'bg-brand-600 text-white shadow-xs'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
                }`}
              >
                {t}
              </button>
            ))}
          </div>

          {/* Category Dropdown */}
          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            className="rounded-full border border-slate-200 bg-slate-50 text-slate-800 dark:border-slate-800 dark:bg-slate-950/80 dark:text-slate-300 px-3.5 py-2 text-xs focus:border-brand-500 focus:outline-none"
          >
            {categories.map((c) => (
              <option key={c} value={c}>
                Category: {c}
              </option>
            ))}
          </select>

          <button
            onClick={() => fetchTxList()}
            className="hover-chip rounded-full border border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400 dark:hover:text-white p-2.5"
            title="Refresh List"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Transactions Table */}
      <div className="overflow-hidden rounded-2xl surface-30 backdrop-blur-md">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800/80 dark:bg-slate-950/40 dark:text-slate-400">
                <th className="px-6 py-4 font-semibold">Transaction</th>
                <th className="px-6 py-4 font-semibold">Category</th>
                <th className="px-6 py-4 font-semibold">Date</th>
                <th className="px-6 py-4 font-semibold">Type</th>
                <th className="px-6 py-4 text-right font-semibold">Amount (₹)</th>
                <th className="px-6 py-4 text-right font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/50">
              {loading && transactions.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-xs text-slate-400">
                    <div className="flex flex-col items-center justify-center gap-2">
                      <RefreshCw className="h-5 w-5 animate-spin text-brand-500" />
                      <span>Loading transactions from database...</span>
                    </div>
                  </td>
                </tr>
              ) : transactions.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-xs text-slate-400">
                    <div className="flex flex-col items-center justify-center gap-3">
                      <p>No transactions found in database.</p>
                      <button
                        onClick={handleSeedData}
                        className="hover-cta rounded-full bg-brand-600 px-5 py-2 text-xs font-semibold text-white shadow-md hover:bg-brand-500"
                      >
                        Populate with Sample Indian Transactions
                      </button>
                    </div>
                  </td>
                </tr>
              ) : (
                transactions.map((tx) => (
                  <tr key={tx.id} className="group hover-row">
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <div
                          className={`flex h-8 w-8 items-center justify-center rounded-lg ${
                            tx.transaction_type === 'income'
                              ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                              : 'bg-rose-500/15 text-rose-600 dark:text-rose-400'
                          }`}
                        >
                          {tx.transaction_type === 'income' ? (
                            <ArrowUpRight className="h-4 w-4" />
                          ) : (
                            <ArrowDownRight className="h-4 w-4" />
                          )}
                        </div>
                        <div>
                          <p className="font-semibold text-slate-900 dark:text-white">{tx.description}</p>
                          {tx.is_flagged_anomaly && (
                            <span className="inline-flex items-center gap-1 text-[11px] text-amber-600 dark:text-amber-400">
                              <AlertTriangle className="h-3 w-3" /> {tx.anomaly_reason || 'Unusual spending detected'}
                            </span>
                          )}
                        </div>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <span className="rounded-lg bg-slate-100 text-slate-700 border border-slate-200 dark:border-transparent dark:bg-slate-800/80 dark:text-slate-300 px-2.5 py-1 text-xs font-medium">
                        {tx.category}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-xs text-slate-500 dark:text-slate-400">{tx.transaction_date}</td>
                    <td className="px-6 py-4">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                          tx.transaction_type === 'income'
                            ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                            : 'bg-rose-500/10 text-rose-600 dark:text-rose-400'
                        }`}
                      >
                        {tx.transaction_type}
                      </span>
                    </td>
                    <td
                      className={`px-6 py-4 text-right font-bold ${
                        tx.transaction_type === 'income'
                          ? 'text-emerald-600 dark:text-emerald-400'
                          : 'text-slate-900 dark:text-slate-100'
                      }`}
                    >
                      {tx.transaction_type === 'income' ? '+' : '-'}{formatINR(tx.amount)}
                    </td>
                    <td className="px-6 py-4 text-right">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => openEditModal(tx)}
                          className="rounded-full p-2 text-slate-400 hover:bg-slate-100 hover:text-brand-600 dark:hover:bg-slate-800 dark:hover:text-brand-300 transition-colors"
                          title="Edit Transaction"
                        >
                          <Edit2 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => setDeleteTargetId(tx.id)}
                          className="rounded-full p-2 text-slate-400 hover:bg-rose-500/10 hover:text-rose-600 dark:hover:text-rose-400 transition-colors"
                          title="Delete Transaction"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add / Edit Transaction Modal (rendered in document.body portal to bypass ancestor transforms) */}
      {(isCreateOpen || editingTx) &&
        createPortal(
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm animate-backdrop-in"
            onClick={() => {
              if (!submitting) {
                setIsCreateOpen(false);
                setEditingTx(null);
              }
            }}
          >
            <div
              className="max-h-[90vh] w-full max-w-md overflow-y-auto rounded-3xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900 p-6 animate-modal-in"
              onClick={(e) => e.stopPropagation()}
            >
            <h3 className="text-lg font-bold text-slate-900 dark:text-white mb-1">
              {editingTx ? 'Edit Transaction' : 'Add New Transaction'}
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mb-5">
              Enter transaction details in INR (₹). Records are immediately saved in your database.
            </p>

            {!editingTx && (
              <div className="mb-4 rounded-2xl border border-indigo-500/25 bg-indigo-500/5 p-3 dark:bg-indigo-500/10">
                <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-bold text-indigo-700 dark:text-indigo-300">
                  <MessageSquareText className="h-3.5 w-3.5" />
                  <span>Quick-Paste UPI / Bank SMS</span>
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={smsText}
                    onChange={(e) => setSmsText(e.target.value)}
                    placeholder="e.g. INR 850 debited at Swiggy via UPI"
                    className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                  <button
                    type="button"
                    onClick={handleParseSms}
                    disabled={parsingSms || !smsText.trim()}
                    className="hover-chip rounded-xl bg-brand-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-brand-500 disabled:opacity-50"
                  >
                    {parsingSms ? 'Parsing...' : 'Auto-Fill'}
                  </button>
                </div>
              </div>
            )}

            {actionError && (
              <div className="mb-4 rounded-xl border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-600 dark:text-rose-300">
                {actionError}
              </div>
            )}

            <form onSubmit={editingTx ? handleUpdateTx : handleCreateTx} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                  Transaction Type
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setFormType('expense')}
                    className={`rounded-full py-2.5 text-xs font-bold transition-all ${
                      formType === 'expense'
                        ? 'bg-rose-600 text-white shadow-md'
                        : 'border border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:text-slate-400 dark:hover:text-white'
                    }`}
                  >
                    Expense (-)
                  </button>
                  <button
                    type="button"
                    onClick={() => setFormType('income')}
                    className={`rounded-full py-2.5 text-xs font-bold transition-all ${
                      formType === 'income'
                        ? 'bg-emerald-600 text-white shadow-md'
                        : 'border border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:text-slate-400 dark:hover:text-white'
                    }`}
                  >
                    Income (+)
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                  Description
                </label>
                <input
                  type="text"
                  required
                  value={formDesc}
                  onChange={(e) => setFormDesc(e.target.value)}
                  placeholder="e.g. Swiggy Food Order, Uber Metro Commute, Amazon Purchase"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-white p-2.5 text-xs focus:border-brand-500 focus:outline-none"
                />

                {/* ML Inference Status */}
                {predicting && (
                  <div className="mt-1.5 flex items-center gap-1.5 text-[11px] text-purple-600 dark:text-purple-400 animate-pulse">
                    <Sparkles className="h-3 w-3" />
                    <span>AI classifying transaction category using TF-IDF + Logistic Regression...</span>
                  </div>
                )}

                {mlPrediction && !predicting && (
                  <div className="mt-2 flex items-center justify-between rounded-xl border border-purple-500/30 bg-purple-500/10 px-3 py-1.5 text-xs text-purple-700 dark:text-purple-300">
                    <div className="flex items-center gap-1.5">
                      <Sparkles className="h-3.5 w-3.5 text-purple-600 dark:text-purple-400" />
                      <span>
                        {mlPrediction.prediction_source === 'active_learning_memory' ? 'Personalized Memory' : 'AI Suggested'}:{' '}
                        <strong className="text-slate-900 dark:text-white">{mlPrediction.predicted_category}</strong>{' '}
                        ({Math.round(mlPrediction.confidence * 100)}%)
                      </span>
                    </div>
                    <span className="text-[10px] text-slate-500 dark:text-slate-400 font-mono">v{mlPrediction.model_version}</span>
                  </div>
                )}

                {correctionFeedback && (
                  <div className="mt-2 flex items-center gap-1.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-700 dark:text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                    <span>{correctionFeedback}</span>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                    Amount (₹)
                  </label>
                  <input
                    type="number"
                    required
                    min="1"
                    step="any"
                    value={formAmount}
                    onChange={(e) => setFormAmount(e.target.value)}
                    placeholder="₹500"
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-white p-2.5 text-xs focus:border-brand-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                    Category {mlPrediction && <span className="text-[10px] text-purple-600 dark:text-purple-400 font-normal">(Auto-selected)</span>}
                  </label>
                  <select
                    value={formCategory}
                    onChange={(e) => handleCategoryChange(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-white p-2.5 text-xs focus:border-brand-500 focus:outline-none"
                  >
                    {categories.filter((c) => c !== 'All').map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">Date</label>
                <input
                  type="date"
                  value={formDate}
                  onChange={(e) => setFormDate(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-white p-2.5 text-xs focus:border-brand-500 focus:outline-none"
                />
              </div>

              <div className="mt-6 flex items-center justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => {
                    setIsCreateOpen(false);
                    setEditingTx(null);
                  }}
                  className="hover-chip rounded-full px-5 py-2 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="hover-cta rounded-full bg-brand-600 px-6 py-2 text-xs font-semibold text-white shadow-md hover:bg-brand-500 disabled:opacity-50"
                >
                  {submitting ? 'Saving...' : editingTx ? 'Update Transaction' : 'Save Transaction'}
                </button>
              </div>
            </form>
            </div>
          </div>,
          document.body
        )}

      <ConfirmDialog
        open={deleteTargetId !== null}
        title="Delete Transaction"
        message="Are you sure you want to permanently remove this transaction from your ledger? This action cannot be undone."
        confirmLabel="Delete"
        loading={deleting}
        onConfirm={confirmDeleteTx}
        onCancel={() => setDeleteTargetId(null)}
      />
    </div>
  );
};
