import React, { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  CalendarClock,
  CheckCircle2,
  PauseCircle,
  PlayCircle,
  Plus,
  RefreshCw,
  Repeat,
  Sparkles,
  Target,
  Trash2,
  Wallet,
} from 'lucide-react';
import {
  contributeGoal,
  createGoal,
  createRecurringRule,
  deleteGoal,
  deleteRecurringRule,
  getPlanningOverview,
  postRecurringNow,
  seedDefaultGoals,
  seedDefaultRecurring,
  toggleRecurringRule,
  type GoalItem,
  type PlanningOverview,
  type RecurringRuleItem,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { formatINR } from '../utils/formatters';

export const PlanningPage: React.FC = () => {
  const toast = useToast();
  const [data, setData] = useState<PlanningOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [goalModalOpen, setGoalModalOpen] = useState(false);
  const [recurringModalOpen, setRecurringModalOpen] = useState(false);
  const [contributingGoal, setContributingGoal] = useState<GoalItem | null>(null);
  const [contributeAmount, setContributeAmount] = useState('2500');
  const [deleteTarget, setDeleteTarget] = useState<{ kind: 'goal' | 'rule'; id: number } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Goal form
  const [goalName, setGoalName] = useState('');
  const [goalCategory, setGoalCategory] = useState('Emergency Fund');
  const [goalTarget, setGoalTarget] = useState('');
  const [goalSaved, setGoalSaved] = useState('0');
  const [goalDate, setGoalDate] = useState('');

  // Recurring form
  const [ruleDesc, setRuleDesc] = useState('');
  const [ruleAmount, setRuleAmount] = useState('');
  const [ruleType, setRuleType] = useState<'expense' | 'income'>('expense');
  const [ruleCategory, setRuleCategory] = useState('Bills');
  const [ruleCadence, setRuleCadence] = useState<'monthly' | 'weekly'>('monthly');
  const [ruleDueDate, setRuleDueDate] = useState(() => new Date().toISOString().split('T')[0]);

  const fetchOverview = useCallback(async () => {
    try {
      setLoading(true);
      const res = await getPlanningOverview();
      setData(res);
    } catch (err) {
      console.error('Failed to load goals & recurring rules:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  const handleCreateGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetNum = parseFloat(goalTarget);
    const savedNum = parseFloat(goalSaved) || 0;
    if (!goalName.trim() || !targetNum || targetNum <= 0) {
      toast.error('Enter a valid goal name and positive target amount');
      return;
    }
    try {
      setSubmitting(true);
      await createGoal({
        name: goalName.trim(),
        category: goalCategory,
        target_amount: targetNum,
        current_amount: Math.max(0, savedNum),
        target_date: goalDate || null,
      });
      toast.success('Savings goal created');
      setGoalModalOpen(false);
      setGoalName('');
      setGoalTarget('');
      setGoalSaved('0');
      setGoalDate('');
      await fetchOverview();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to create goal');
    } finally {
      setSubmitting(false);
    }
  };

  const handleContribute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!contributingGoal) return;
    const amt = parseFloat(contributeAmount);
    if (!amt || amt <= 0) {
      toast.error('Enter a positive contribution amount');
      return;
    }
    try {
      setSubmitting(true);
      await contributeGoal(contributingGoal.id, amt);
      toast.success(`Added ${formatINR(amt)} to ${contributingGoal.name}`);
      setContributingGoal(null);
      await fetchOverview();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to contribute');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateRule = async (e: React.FormEvent) => {
    e.preventDefault();
    const amt = parseFloat(ruleAmount);
    if (!ruleDesc.trim() || !amt || amt <= 0) {
      toast.error('Enter a valid description and positive amount');
      return;
    }
    try {
      setSubmitting(true);
      await createRecurringRule({
        description: ruleDesc.trim(),
        amount: amt,
        transaction_type: ruleType,
        category: ruleCategory,
        cadence: ruleCadence,
        next_due_date: ruleDueDate,
      });
      toast.success('Recurring schedule added');
      setRecurringModalOpen(false);
      setRuleDesc('');
      setRuleAmount('');
      await fetchOverview();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to add recurring bill');
    } finally {
      setSubmitting(false);
    }
  };

  const handlePostNow = async (rule: RecurringRuleItem) => {
    try {
      await postRecurringNow(rule.id);
      toast.success(`Logged "${rule.description}" and advanced next due date`);
      await fetchOverview();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to log recurring payment');
    }
  };

  const handleToggleRule = async (rule: RecurringRuleItem) => {
    try {
      await toggleRecurringRule(rule.id);
      toast.success(rule.is_active ? 'Schedule paused' : 'Schedule resumed');
      await fetchOverview();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to update schedule');
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      setSubmitting(true);
      if (deleteTarget.kind === 'goal') {
        await deleteGoal(deleteTarget.id);
        toast.success('Savings goal deleted');
      } else {
        await deleteRecurringRule(deleteTarget.id);
        toast.success('Recurring bill deleted');
      }
      setDeleteTarget(null);
      await fetchOverview();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Delete failed');
    } finally {
      setSubmitting(false);
    }
  };

  const goals = data?.goals || [];
  const rules = data?.recurring_rules || [];
  const goalPct =
    data && data.total_goals_target > 0
      ? Math.min(100, Math.round((data.total_goals_saved / data.total_goals_target) * 100))
      : 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Savings Goals &amp; Recurring Bills
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Track sinking funds, target milestones, monthly SIPs, rent, and upcoming bill commitments
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => setGoalModalOpen(true)}
            className="hover-cta flex min-h-[40px] items-center gap-1.5 rounded-full bg-brand-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-brand-600/25 hover:bg-brand-500"
          >
            <Plus className="h-4 w-4" />
            <span>New Goal</span>
          </button>
          <button
            onClick={() => setRecurringModalOpen(true)}
            className="hover-chip flex min-h-[40px] items-center gap-1.5 rounded-full border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:border-brand-500/40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <Repeat className="h-3.5 w-3.5 text-brand-500" />
            <span>Add Recurring Bill</span>
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-2xl surface-30 accent-10-define p-5 hover-lift">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Goals Funded
            </span>
            <Target className="h-4 w-4 text-brand-500" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-slate-900 dark:text-white">
            {formatINR(data?.total_goals_saved || 0)}
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            of {formatINR(data?.total_goals_target || 0)} target ({goalPct}%)
          </p>
        </div>

        <div className="rounded-2xl surface-30 p-5 hover-lift">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Monthly Recurring Outflow
            </span>
            <Wallet className="h-4 w-4 text-indigo-500" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-slate-900 dark:text-white">
            {formatINR(data?.monthly_recurring_commitments || 0)}
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Active fixed bills, rent &amp; SIP commitments
          </p>
        </div>

        <div className="rounded-2xl surface-30 p-5 hover-lift">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Due Within 5 Days
            </span>
            <CalendarClock className="h-4 w-4 text-amber-500" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-slate-900 dark:text-white">
            {data?.due_soon_count || 0}
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Upcoming schedules needing review or posting
          </p>
        </div>
      </div>

      {loading && !data ? (
        <div className="flex items-center justify-center py-12 text-xs text-slate-400">
          <RefreshCw className="mr-2 h-4 w-4 animate-spin text-brand-500" />
          Loading goals &amp; recurring schedules...
        </div>
      ) : (
        <>
          {/* Savings Goals Section */}
          <section className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Savings Goals &amp; Sinking Funds
              </h3>
              {goals.length === 0 && (
                <button
                  onClick={async () => {
                    await seedDefaultGoals();
                    toast.success('Starter savings goals seeded');
                    await fetchOverview();
                  }}
                  className="hover-chip inline-flex items-center gap-1.5 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-1.5 text-xs font-semibold text-indigo-600 dark:text-indigo-300"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Seed Starter Goals</span>
                </button>
              )}
            </div>

            {goals.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
                No savings goals added yet. Create a goal for your Emergency Reserve, Trip, or Gadget upgrade.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                {goals.map((g) => (
                  <div key={g.id} className="rounded-2xl surface-30 p-5 hover-lift">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="rounded-full bg-brand-500/10 px-2.5 py-0.5 text-[10px] font-bold text-brand-600 dark:text-brand-400">
                          {g.category}
                        </span>
                        <h4 className="mt-1.5 text-sm font-bold text-slate-900 dark:text-white">
                          {g.name}
                        </h4>
                      </div>
                      <button
                        onClick={() => setDeleteTarget({ kind: 'goal', id: g.id })}
                        className="rounded-full p-1.5 text-slate-400 hover:bg-rose-500/10 hover:text-rose-500"
                        title="Delete Goal"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <div className="mt-4 flex items-baseline justify-between">
                      <span className="text-lg font-extrabold text-slate-900 dark:text-white">
                        {formatINR(g.current_amount)}
                      </span>
                      <span className="text-xs text-slate-500 dark:text-slate-400">
                        of {formatINR(g.target_amount)} ({g.progress_percentage}%)
                      </span>
                    </div>

                    <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${
                          g.is_completed ? 'bg-emerald-500' : 'bg-gradient-to-r from-brand-600 to-indigo-400'
                        }`}
                        style={{ width: `${g.progress_percentage}%` }}
                      />
                    </div>

                    <div className="mt-4 flex items-center justify-between gap-2">
                      <span className="text-[11px] text-slate-500 dark:text-slate-400">
                        {g.is_completed
                          ? 'Target Reached!'
                          : `${formatINR(g.remaining_amount)} to go`}
                        {g.target_date ? ` • ${g.target_date}` : ''}
                      </span>
                      {!g.is_completed ? (
                        <button
                          onClick={() => {
                            setContributingGoal(g);
                            setContributeAmount('2500');
                          }}
                          className="hover-chip rounded-full bg-emerald-500/15 px-3 py-1 text-[11px] font-bold text-emerald-700 hover:bg-emerald-500/25 dark:text-emerald-300"
                        >
                          + Contribute
                        </button>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-500">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Funded
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Recurring Bills & SIPs Section */}
          <section className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Recurring Bills, Subscriptions &amp; SIPs
              </h3>
              {rules.length === 0 && (
                <button
                  onClick={async () => {
                    await seedDefaultRecurring();
                    toast.success('Starter recurring schedules seeded');
                    await fetchOverview();
                  }}
                  className="hover-chip inline-flex items-center gap-1.5 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-1.5 text-xs font-semibold text-indigo-600 dark:text-indigo-300"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Seed Starter Schedules</span>
                </button>
              )}
            </div>

            {rules.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
                No recurring schedules yet. Add monthly rent, SIPs, fiber broadband, or salary templates.
              </div>
            ) : (
              <div className="space-y-2.5">
                {rules.map((r) => {
                  const dueSoon = r.is_active && r.days_until_due <= 3;
                  return (
                    <div
                      key={r.id}
                      className={`flex flex-col justify-between gap-3 rounded-2xl surface-30 p-4 sm:flex-row sm:items-center ${
                        !r.is_active ? 'opacity-65' : ''
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <div
                          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                            r.transaction_type === 'income'
                              ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                              : 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-400'
                          }`}
                        >
                          <Repeat className="h-4 w-4" />
                        </div>
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-bold text-slate-900 dark:text-white">
                              {r.description}
                            </span>
                            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                              {r.cadence} &bull; {r.category}
                            </span>
                            {dueSoon && (
                              <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold text-amber-600 dark:text-amber-400">
                                {r.days_until_due <= 0 ? 'Due now' : `Due in ${r.days_until_due}d`}
                              </span>
                            )}
                          </div>
                          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                            Next due: {r.next_due_date}
                            {r.last_posted_date ? ` • Last posted: ${r.last_posted_date}` : ''}
                          </p>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                        <span
                          className={`mr-2 text-sm font-extrabold ${
                            r.transaction_type === 'income'
                              ? 'text-emerald-600 dark:text-emerald-400'
                              : 'text-slate-900 dark:text-white'
                          }`}
                        >
                          {r.transaction_type === 'income' ? '+' : '-'}
                          {formatINR(r.amount)}
                        </span>
                        <button
                          onClick={() => handlePostNow(r)}
                          className="hover-chip rounded-full bg-brand-600 px-3 py-1.5 text-[11px] font-semibold text-white shadow-sm hover:bg-brand-500"
                        >
                          Post Now
                        </button>
                        <button
                          onClick={() => handleToggleRule(r)}
                          className="hover-chip rounded-full border border-slate-200 p-1.5 text-slate-500 hover:text-slate-900 dark:border-slate-700 dark:text-slate-300 dark:hover:text-white"
                          title={r.is_active ? 'Pause schedule' : 'Resume schedule'}
                        >
                          {r.is_active ? <PauseCircle className="h-4 w-4" /> : <PlayCircle className="h-4 w-4" />}
                        </button>
                        <button
                          onClick={() => setDeleteTarget({ kind: 'rule', id: r.id })}
                          className="rounded-full p-1.5 text-slate-400 hover:bg-rose-500/10 hover:text-rose-500"
                          title="Delete schedule"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </>
      )}

      {/* Create Goal Modal */}
      {goalModalOpen &&
        createPortal(
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm" onClick={() => setGoalModalOpen(false)}>
            <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-slate-900" onClick={(e) => e.stopPropagation()}>
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">Create Savings Goal</h3>
              <form onSubmit={handleCreateGoal} className="mt-4 space-y-3.5">
                <input
                  type="text"
                  required
                  placeholder="Goal name (e.g., Goa Beach Trip)"
                  value={goalName}
                  onChange={(e) => setGoalName(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
                <div className="grid grid-cols-2 gap-3">
                  <select
                    value={goalCategory}
                    onChange={(e) => setGoalCategory(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    {['Emergency Fund', 'Travel', 'Gadget', 'Investments', 'Education', 'General'].map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                  <input
                    type="date"
                    value={goalDate}
                    onChange={(e) => setGoalDate(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <input
                    type="number"
                    required
                    min="1"
                    step="0.01"
                    placeholder="Target ₹"
                    value={goalTarget}
                    onChange={(e) => setGoalTarget(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    placeholder="Already saved ₹"
                    value={goalSaved}
                    onChange={(e) => setGoalSaved(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <button type="button" onClick={() => setGoalModalOpen(false)} className="rounded-full border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 dark:border-slate-700 dark:text-slate-300">Cancel</button>
                  <button type="submit" disabled={submitting} className="rounded-full bg-brand-600 px-5 py-2 text-xs font-semibold text-white hover:bg-brand-500">Save Goal</button>
                </div>
              </form>
            </div>
          </div>,
          document.body
        )}

      {/* Contribute to Goal Modal */}
      {contributingGoal &&
        createPortal(
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm" onClick={() => setContributingGoal(null)}>
            <div className="w-full max-w-sm rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-slate-900" onClick={(e) => e.stopPropagation()}>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Contribute to {contributingGoal.name}</h3>
              <form onSubmit={handleContribute} className="mt-4 space-y-4">
                <input
                  type="number"
                  required
                  min="1"
                  step="0.01"
                  value={contributeAmount}
                  onChange={(e) => setContributeAmount(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
                <div className="flex justify-end gap-2">
                  <button type="button" onClick={() => setContributingGoal(null)} className="rounded-full border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 dark:border-slate-700 dark:text-slate-300">Cancel</button>
                  <button type="submit" disabled={submitting} className="rounded-full bg-emerald-600 px-5 py-2 text-xs font-semibold text-white hover:bg-emerald-500">Add Funds</button>
                </div>
              </form>
            </div>
          </div>,
          document.body
        )}

      {/* Create Recurring Rule Modal */}
      {recurringModalOpen &&
        createPortal(
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm" onClick={() => setRecurringModalOpen(false)}>
            <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-slate-900" onClick={(e) => e.stopPropagation()}>
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">Add Recurring Bill or SIP</h3>
              <form onSubmit={handleCreateRule} className="mt-4 space-y-3.5">
                <input
                  type="text"
                  required
                  placeholder="Description (e.g., Airtel Fiber Broadband)"
                  value={ruleDesc}
                  onChange={(e) => setRuleDesc(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
                <div className="grid grid-cols-2 gap-3">
                  <input
                    type="number"
                    required
                    min="1"
                    step="0.01"
                    placeholder="Amount ₹"
                    value={ruleAmount}
                    onChange={(e) => setRuleAmount(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                  <select
                    value={ruleType}
                    onChange={(e) => setRuleType(e.target.value as 'income' | 'expense')}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    <option value="expense">Expense</option>
                    <option value="income">Income</option>
                  </select>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <select
                    value={ruleCategory}
                    onChange={(e) => setRuleCategory(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    {['Bills', 'Rent', 'Investments', 'Entertainment', 'Travel', 'Food', 'Healthcare', 'Salary'].map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                  <select
                    value={ruleCadence}
                    onChange={(e) => setRuleCadence(e.target.value as 'monthly' | 'weekly')}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    <option value="monthly">Monthly</option>
                    <option value="weekly">Weekly</option>
                  </select>
                  <input
                    type="date"
                    required
                    value={ruleDueDate}
                    onChange={(e) => setRuleDueDate(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2.5 text-xs dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  />
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <button type="button" onClick={() => setRecurringModalOpen(false)} className="rounded-full border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 dark:border-slate-700 dark:text-slate-300">Cancel</button>
                  <button type="submit" disabled={submitting} className="rounded-full bg-brand-600 px-5 py-2 text-xs font-semibold text-white hover:bg-brand-500">Save Schedule</button>
                </div>
              </form>
            </div>
          </div>,
          document.body
        )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title={deleteTarget?.kind === 'goal' ? 'Delete Savings Goal' : 'Delete Recurring Bill'}
        message="Are you sure you want to remove this entry? Logged past transactions remain unchanged."
        confirmLabel="Delete"
        loading={submitting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
};
