/**
 * Shared formatting and API error extraction utilities for FinWise AI.
 */

export function formatINR(
  amount: number,
  fractionDigits: number = 2
): string {
  return `₹${Number(amount || 0).toLocaleString('en-IN', {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  })}`;
}

export function getTimeGreeting(date: Date = new Date()): string {
  const hour = date.getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
}

export function getApiErrorMessage(err: unknown, fallback: string): string {
  if (typeof err === 'object' && err !== null) {
    const anyErr = err as {
      response?: { data?: { detail?: string } };
      message?: string;
    };
    if (anyErr.response?.data?.detail) {
      return anyErr.response.data.detail;
    }
    if (anyErr.message) {
      return anyErr.message;
    }
  }
  return fallback;
}
