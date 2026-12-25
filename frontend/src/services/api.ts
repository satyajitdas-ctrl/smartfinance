import axios from 'axios';
import type { AuthResponse, SystemHealth, User, Transaction } from '../types';

function normalizeApiHost(rawHost: string): string {
  const clean = rawHost.trim().replace(/^https?:\/\//, '').replace(/\/+$/, '');
  // Render `fromService` `property: host` injects the bare service slug without `.onrender.com`
  const fullHost =
    clean.includes('.') || clean.startsWith('localhost')
      ? clean
      : `${clean}.onrender.com`;
  return `https://${fullHost}/api/v1`;
}

const resolvedRemoteUrl =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.VITE_API_HOST
    ? normalizeApiHost(String(import.meta.env.VITE_API_HOST))
    : '');

const API_BASE_URL =
  resolvedRemoteUrl ||
  (typeof window !== 'undefined' &&
  (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
    ? 'http://127.0.0.1:8000/api/v1'
    : '/api/v1');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Fast in-memory + sessionStorage SWR cache + in-flight deduplication + single-roundtrip bootstrap
interface CacheEntry<T> {
  data: T;
  timestamp: number;
}
const apiMemoryCache = new Map<string, CacheEntry<any>>();
const inflightRequests = new Map<string, Promise<any>>();
const SWR_PREFIX = 'finwise_swr_v1:';
let activeBootstrap: Promise<void> | null = null;

const getTokenScope = (): string => {
  if (typeof window === 'undefined') return 'anon';
  const tok = localStorage.getItem('finwise_token') || '';
  return tok ? tok.slice(-10) : 'anon';
};

const makeCacheKey = (url: string, params?: Record<string, any>): string =>
  `${url}:${JSON.stringify(params || {})}`;

const writeCache = (cacheKey: string, data: any) => {
  const entry = { data, timestamp: Date.now() };
  apiMemoryCache.set(cacheKey, entry);
  if (typeof window !== 'undefined') {
    try {
      sessionStorage.setItem(`${SWR_PREFIX}${getTokenScope()}:${cacheKey}`, JSON.stringify(entry));
    } catch {
      // Ignore storage quota errors
    }
  }
};

const readCache = <T>(cacheKey: string, ttlMs: number): T | null => {
  const mem = apiMemoryCache.get(cacheKey);
  if (mem && Date.now() - mem.timestamp < ttlMs) {
    return mem.data as T;
  }
  if (typeof window !== 'undefined') {
    try {
      const raw = sessionStorage.getItem(`${SWR_PREFIX}${getTokenScope()}:${cacheKey}`);
      if (raw) {
        const parsed = JSON.parse(raw) as CacheEntry<T>;
        if (parsed && Date.now() - parsed.timestamp < ttlMs) {
          apiMemoryCache.set(cacheKey, parsed);
          return parsed.data;
        }
      }
    } catch {
      // Ignore parse errors
    }
  }
  return null;
};

export const clearApiCache = () => {
  apiMemoryCache.clear();
  inflightRequests.clear();
  activeBootstrap = null;
  if (typeof window !== 'undefined') {
    try {
      for (let i = sessionStorage.length - 1; i >= 0; i--) {
        const k = sessionStorage.key(i);
        if (k && k.startsWith(SWR_PREFIX)) sessionStorage.removeItem(k);
      }
    } catch {
      // Ignore storage errors
    }
    window.dispatchEvent(new CustomEvent('finwise:data-updated'));
  }
};

export const cachedGet = async <T>(
  url: string,
  params?: Record<string, any>,
  ttlMs: number = 45000
): Promise<T> => {
  const cacheKey = makeCacheKey(url, params);
  const cached = readCache<T>(cacheKey, ttlMs);
  if (cached !== null) {
    return cached;
  }

  if (activeBootstrap && url !== '/analytics/bootstrap') {
    await activeBootstrap.catch(() => undefined);
    const hydrated = readCache<T>(cacheKey, ttlMs);
    if (hydrated !== null) {
      return hydrated;
    }
  }

  const inflight = inflightRequests.get(cacheKey);
  if (inflight) {
    return inflight as Promise<T>;
  }

  const req = apiClient
    .get<T>(url, { params })
    .then((res) => {
      writeCache(cacheKey, res.data);
      return res.data;
    })
    .finally(() => {
      inflightRequests.delete(cacheKey);
    });

  inflightRequests.set(cacheKey, req);
  return req;
};

export const bootstrapWorkspace = (): Promise<void> => {
  if (activeBootstrap) return activeBootstrap;
  activeBootstrap = apiClient
    .get('/analytics/bootstrap')
    .then((res) => {
      const b = res.data || {};
      const now = new Date();
      const monthParams = { month: now.getMonth() + 1, year: now.getFullYear() };
      if (b.summary) writeCache(makeCacheKey('/transactions/summary'), b.summary);
      if (b.transactions) {
        writeCache(makeCacheKey('/transactions', { limit: 100 }), b.transactions);
        writeCache(makeCacheKey('/transactions', {}), b.transactions);
      }
      if (b.cashflow_trends) writeCache(makeCacheKey('/analytics/cashflow-trends'), b.cashflow_trends);
      if (b.category_breakdown) writeCache(makeCacheKey('/analytics/category-breakdown'), b.category_breakdown);
      if (b.monthly_comparison) writeCache(makeCacheKey('/analytics/monthly-comparison'), b.monthly_comparison);
      if (b.budgets_status) writeCache(makeCacheKey('/budgets/status', monthParams), b.budgets_status);
      if (b.planning_overview) writeCache(makeCacheKey('/planning/overview'), b.planning_overview);
      if (b.anomalies) writeCache(makeCacheKey('/ml/anomalies'), b.anomalies);
      if (b.alerts) writeCache(makeCacheKey('/analytics/alerts'), b.alerts);
    })
    .catch(() => undefined)
    .finally(() => {
      activeBootstrap = null;
    });
  return activeBootstrap;
};

// Attach Authorization header if access token exists
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('finwise_token');
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auto-invalidate cache on mutations & intercept 401 Unauthorized
apiClient.interceptors.response.use(
  (response) => {
    const method = response.config.method?.toLowerCase();
    if (method && ['post', 'put', 'delete', 'patch'].includes(method)) {
      clearApiCache();
    }
    return response;
  },
  (error) => {
    if (error.response && error.response.status === 401) {
      clearApiCache();
      localStorage.removeItem('finwise_token');
      localStorage.removeItem('finwise_user');
      const reqUrl = String(error.config?.url || '');
      if (!reqUrl.includes('/auth/me') && window.location.pathname !== '/login') {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

// System Health API
export const checkHealth = async (): Promise<SystemHealth> => {
  return cachedGet<SystemHealth>('/health', undefined, 30000);
};

// Auth APIs
export const registerUser = async (data: {
  name: string;
  email: string;
  password: string;
  currency?: string;
}): Promise<AuthResponse> => {
  clearApiCache();
  const response = await apiClient.post<AuthResponse>('/auth/register', data);
  return response.data;
};

export const loginUser = async (data: {
  email: string;
  password: string;
}): Promise<AuthResponse> => {
  clearApiCache();
  const response = await apiClient.post<AuthResponse>('/auth/login', data);
  return response.data;
};

export const getCurrentUser = async (): Promise<User> => {
  return cachedGet<User>('/auth/me', undefined, 60000);
};

// Transaction APIs
export interface TransactionFilters {
  search?: string;
  category?: string;
  transaction_type?: 'income' | 'expense' | 'all';
  start_date?: string;
  end_date?: string;
  skip?: number;
  limit?: number;
}

export interface TransactionSummaryData {
  total_income: number;
  total_expenses: number;
  current_balance: number;
  total_savings: number;
  savings_rate_percentage: number;
  monthly_spending: number;
  transactions_count: number;
}

export const getTransactions = async (filters?: TransactionFilters): Promise<Transaction[]> => {
  const params: Record<string, any> = {};
  if (filters?.search) params.search = filters.search;
  if (filters?.category && filters.category !== 'All') params.category = filters.category;
  if (filters?.transaction_type && filters.transaction_type !== 'all') {
    params.transaction_type = filters.transaction_type;
  }
  if (filters?.start_date) params.start_date = filters.start_date;
  if (filters?.end_date) params.end_date = filters.end_date;
  if (filters?.skip !== undefined) params.skip = filters.skip;
  if (filters?.limit !== undefined) params.limit = filters.limit;

  return cachedGet<Transaction[]>('/transactions', params, 45000);
};

export const createTransaction = async (data: {
  description: string;
  amount: number;
  transaction_type: 'income' | 'expense';
  category: string;
  transaction_date: string;
}): Promise<Transaction> => {
  const response = await apiClient.post<Transaction>('/transactions', data);
  return response.data;
};

export const updateTransaction = async (
  id: number,
  data: Partial<Transaction>
): Promise<Transaction> => {
  const response = await apiClient.put<Transaction>(`/transactions/${id}`, data);
  return response.data;
};

export const deleteTransaction = async (id: number): Promise<{ message: string; id: number }> => {
  const response = await apiClient.delete<{ message: string; id: number }>(`/transactions/${id}`);
  return response.data;
};

export const getTransactionSummary = async (): Promise<TransactionSummaryData> => {
  return cachedGet<TransactionSummaryData>('/transactions/summary', undefined, 45000);
};

export const seedTransactions = async (): Promise<Transaction[]> => {
  const response = await apiClient.post<Transaction[]>('/transactions/seed');
  return response.data;
};

// Analytics APIs
export interface CategoryBreakdownItem {
  category: string;
  amount: number;
  percentage: number;
  count: number;
  color: string;
}

export interface MonthlyComparisonItem {
  category: string;
  current_month: number;
  previous_month: number;
  difference: number;
  percentage_change: number;
  trend: 'increased' | 'decreased' | 'neutral';
}

export interface CashflowTrendItem {
  month: string;
  year: number;
  income: number;
  expenses: number;
  savings: number;
}

export const getCategoryBreakdown = async (): Promise<{
  total_expense: number;
  categories: CategoryBreakdownItem[];
}> => {
  return cachedGet<{ total_expense: number; categories: CategoryBreakdownItem[] }>(
    '/analytics/category-breakdown',
    undefined,
    45000
  );
};

export const getMonthlyComparison = async (): Promise<{
  current_month: string;
  previous_month: string;
  categories: MonthlyComparisonItem[];
}> => {
  return cachedGet<{
    current_month: string;
    previous_month: string;
    categories: MonthlyComparisonItem[];
  }>('/analytics/monthly-comparison', undefined, 45000);
};

export const getCashflowTrends = async (): Promise<CashflowTrendItem[]> => {
  return cachedGet<CashflowTrendItem[]>('/analytics/cashflow-trends', undefined, 45000);
};

export interface AlertItem {
  id: string;
  transaction_id?: number;
  type: 'budget_exceeded' | 'budget_warning' | 'anomaly_flag' | 'upcoming_bill';
  severity: 'critical' | 'warning';
  category: string;
  title: string;
  message: string;
  amount: number;
  limit?: number;
  percentage?: number;
  score?: number;
  route: string;
  action_label: string;
  timestamp: string;
}

export interface AlertsResponse {
  total_count: number;
  critical_count: number;
  warning_count: number;
  alerts: AlertItem[];
}

export const getLiveAlerts = async (): Promise<AlertsResponse> => {
  return cachedGet<AlertsResponse>('/analytics/alerts', undefined, 30000);
};

// Machine Learning APIs
export interface CategoryPrediction {
  description: string;
  predicted_category: string;
  confidence: number;
  model_version: string;
  prediction_source?: string;
  top_candidates?: Array<{ category: string; confidence: number }>;
}

export const predictCategory = async (description: string): Promise<CategoryPrediction> => {
  const response = await apiClient.post<CategoryPrediction>('/ml/predict-category', {
    description,
  });
  return response.data;
};

export const correctCategory = async (data: {
  description: string;
  original_category: string;
  corrected_category: string;
}): Promise<any> => {
  const response = await apiClient.post('/ml/correct-category', data);
  return response.data;
};

export const getModelInfo = async (): Promise<any> => {
  return cachedGet('/ml/model-info', undefined, 30000);
};

// ----------------------------------------------------
// Budget APIs
// ----------------------------------------------------

export interface BudgetStatusItem {
  id: number;
  category: string;
  monthly_limit: number;
  spent_amount: number;
  remaining_amount: number;
  percentage_used: number;
  month: number;
  year: number;
  is_exceeded: boolean;
}

export interface BudgetStatusResponse {
  month: number;
  year: number;
  total_budget: number;
  total_spent: number;
  overall_percentage_used: number;
  is_overall_exceeded: boolean;
  budgets: BudgetStatusItem[];
}

export const getBudgetsStatus = async (
  month?: number,
  year?: number
): Promise<BudgetStatusResponse> => {
  const params: any = {};
  if (month) params.month = month;
  if (year) params.year = year;
  return cachedGet<BudgetStatusResponse>('/budgets/status', params, 45000);
};

export const createOrUpdateBudget = async (data: {
  category: string;
  monthly_limit: number;
  month: number;
  year: number;
}): Promise<any> => {
  const response = await apiClient.post('/budgets/', data);
  return response.data;
};

export const updateBudgetLimit = async (id: number, monthly_limit: number): Promise<any> => {
  const response = await apiClient.put(`/budgets/${id}`, { monthly_limit });
  return response.data;
};

export const deleteBudget = async (id: number): Promise<any> => {
  const response = await apiClient.delete(`/budgets/${id}`);
  return response.data;
};

export const seedDefaultBudgets = async (month?: number, year?: number): Promise<any[]> => {
  const params: any = {};
  if (month) params.month = month;
  if (year) params.year = year;
  const response = await apiClient.post<any[]>('/budgets/seed-defaults', {}, { params });
  return response.data;
};

export const copyPreviousBudgets = async (month?: number, year?: number): Promise<any[]> => {
  const params: any = {};
  if (month) params.month = month;
  if (year) params.year = year;
  const response = await apiClient.post<any[]>('/budgets/copy-previous', {}, { params });
  return response.data;
};

// ----------------------------------------------------
// UPI / Bank SMS Parser & Savings Goals / Recurring Bills
// ----------------------------------------------------

export interface SmsParseResult {
  description: string;
  amount: number;
  transaction_type: 'income' | 'expense';
  category: string;
  confidence: number;
  transaction_date: string;
}

export const parseUpiSms = async (raw_text: string): Promise<SmsParseResult> => {
  const response = await apiClient.post<SmsParseResult>('/ml/parse-sms', { raw_text });
  return response.data;
};

export interface GoalItem {
  id: number;
  user_id: number;
  name: string;
  category: string;
  target_amount: number;
  current_amount: number;
  remaining_amount: number;
  progress_percentage: number;
  is_completed: boolean;
  target_date?: string | null;
  created_at: string;
}

export interface RecurringRuleItem {
  id: number;
  user_id: number;
  description: string;
  amount: number;
  transaction_type: 'income' | 'expense';
  category: string;
  cadence: 'monthly' | 'weekly';
  next_due_date: string;
  is_active: boolean;
  last_posted_date?: string | null;
  days_until_due: number;
  created_at: string;
}

export interface PlanningOverview {
  total_goals_target: number;
  total_goals_saved: number;
  monthly_recurring_commitments: number;
  due_soon_count: number;
  goals: GoalItem[];
  recurring_rules: RecurringRuleItem[];
}

export const getPlanningOverview = async (): Promise<PlanningOverview> => {
  return cachedGet<PlanningOverview>('/planning/overview', undefined, 45000);
};

export const createGoal = async (data: {
  name: string;
  category: string;
  target_amount: number;
  current_amount?: number;
  target_date?: string | null;
}): Promise<GoalItem> => {
  const response = await apiClient.post<GoalItem>('/planning/goals', data);
  return response.data;
};

export const contributeGoal = async (id: number, amount: number): Promise<GoalItem> => {
  const response = await apiClient.post<GoalItem>(`/planning/goals/${id}/contribute`, { amount });
  return response.data;
};

export const deleteGoal = async (id: number): Promise<void> => {
  await apiClient.delete(`/planning/goals/${id}`);
};

export const seedDefaultGoals = async (): Promise<GoalItem[]> => {
  const response = await apiClient.post<GoalItem[]>('/planning/goals/seed-defaults');
  return response.data;
};

export const createRecurringRule = async (data: {
  description: string;
  amount: number;
  transaction_type: 'income' | 'expense';
  category: string;
  cadence: 'monthly' | 'weekly';
  next_due_date: string;
}): Promise<RecurringRuleItem> => {
  const response = await apiClient.post<RecurringRuleItem>('/planning/recurring', data);
  return response.data;
};

export const toggleRecurringRule = async (id: number): Promise<RecurringRuleItem> => {
  const response = await apiClient.patch<RecurringRuleItem>(`/planning/recurring/${id}/toggle`);
  return response.data;
};

export const postRecurringNow = async (id: number): Promise<{ rule: RecurringRuleItem; transaction_id: number }> => {
  const response = await apiClient.post<{ rule: RecurringRuleItem; transaction_id: number }>(`/planning/recurring/${id}/post-now`);
  return response.data;
};

export const deleteRecurringRule = async (id: number): Promise<void> => {
  await apiClient.delete(`/planning/recurring/${id}`);
};

export const seedDefaultRecurring = async (): Promise<RecurringRuleItem[]> => {
  const response = await apiClient.post<RecurringRuleItem[]>('/planning/recurring/seed-defaults');
  return response.data;
};

// ----------------------------------------------------
// Anomaly Detection & Forecasting APIs
// ----------------------------------------------------

export interface AnomalyItem {
  transaction_id: number;
  description: string;
  amount: number;
  category: string;
  transaction_date: string;
  anomaly_reason: string;
  anomaly_score: number;
  review_status: string;
}

export interface ForecastItem {
  category: string;
  predicted_amount: number;
  historical_avg: number;
  trend: 'increasing' | 'decreasing' | 'stable';
}

export interface ForecastResponse {
  forecast_month: string;
  total_predicted_expense: number;
  current_budget: number;
  budget_variance: number;
  is_budget_exceeded: boolean;
  categories: ForecastItem[];
  disclaimer: string;
}

export const getAnomalies = async (): Promise<AnomalyItem[]> => {
  return cachedGet<AnomalyItem[]>('/ml/anomalies', undefined, 45000);
};

export const triggerAnomalyScan = async (): Promise<{
  message: string;
  anomalies_detected: number;
  anomalies: AnomalyItem[];
}> => {
  const response = await apiClient.post('/ml/anomalies/detect');
  return response.data;
};

export const reviewAnomaly = async (
  transaction_id: number,
  status_choice: string = 'confirmed_ok'
): Promise<any> => {
  const response = await apiClient.post(
    `/ml/anomalies/${transaction_id}/review?status_choice=${status_choice}`
  );
  return response.data;
};

export const getExpenseForecast = async (): Promise<ForecastResponse> => {
  return cachedGet<ForecastResponse>('/ml/forecast', undefined, 45000);
};

// ----------------------------------------------------
// AI Finance Assistant APIs
// ----------------------------------------------------

export interface ChatMessage {
  id?: number;
  message: string;
  response: string;
  intent?: string;
  created_at?: string;
}

export const sendChatMessage = async (message: string): Promise<ChatMessage> => {
  const response = await apiClient.post<ChatMessage>('/assistant/chat', { message });
  return response.data;
};

export const getChatHistory = async (): Promise<ChatMessage[]> => {
  return cachedGet<ChatMessage[]>('/assistant/history', undefined, 45000);
};

// Warm both route API payloads silently before navigation
export const prefetchRouteData = (path: string): void => {
  const safe = (p: Promise<unknown>) => p.catch(() => undefined);
  if (path === '/' || path === '/dashboard') {
    safe(getTransactionSummary());
    safe(getTransactions({ limit: 100 }));
    safe(getCashflowTrends());
    safe(getAnomalies());
  } else if (path === '/transactions') {
    safe(getTransactions());
  } else if (path === '/budgets') {
    const now = new Date();
    safe(getBudgetsStatus(now.getMonth() + 1, now.getFullYear()));
  } else if (path === '/analytics') {
    safe(getCashflowTrends());
    safe(getCategoryBreakdown());
    safe(getMonthlyComparison());
  } else if (path === '/insights') {
    safe(getAnomalies());
    safe(getExpenseForecast());
    safe(getMonthlyComparison());
    safe(getCategoryBreakdown());
  } else if (path === '/assistant') {
    safe(getChatHistory());
  } else if (path === '/planning') {
    safe(getPlanningOverview());
  }
};

export const clearChatHistory = async (): Promise<{ message: string }> => {
  const response = await apiClient.delete<{ message: string }>('/assistant/history');
  return response.data;
};

// ----------------------------------------------------
// Reports & CSV Import/Export APIs
// ----------------------------------------------------

export interface CSVImportResult {
  message: string;
  total_rows_evaluated: number;
  imported_count: number;
  duplicates_skipped: number;
  errors_count: number;
  errors: string[];
}

export const downloadSampleCSV = async (): Promise<void> => {
  const response = await apiClient.get('/reports/sample-csv', { responseType: 'blob' });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', 'finwise_sample_transactions.csv');
  document.body.appendChild(link);
  link.click();
  link.remove();
};

export const exportTransactionsCSV = async (): Promise<void> => {
  const response = await apiClient.get('/reports/export-csv', { responseType: 'blob' });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', 'finwise_transactions.csv');
  document.body.appendChild(link);
  link.click();
  link.remove();
};

export const importTransactionsCSV = async (file: File): Promise<CSVImportResult> => {
  const formData = new FormData();
  formData.append('file', file);
  const response = await apiClient.post<CSVImportResult>('/reports/import-csv', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
};
