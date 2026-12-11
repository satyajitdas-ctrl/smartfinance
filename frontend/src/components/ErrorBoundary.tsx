import React from 'react';
import { AlertTriangle, RefreshCw, Home } from 'lucide-react';

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

/**
 * Application-wide React Error Boundary providing graceful recovery
 * when a lazy route or chart component encounters an unexpected render exception.
 */
export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  ErrorBoundaryState
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      errorMessage: error?.message || 'An unexpected rendering error occurred.',
    };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    console.error('FinWise UI ErrorBoundary caught:', error, info);
  }

  handleReset = (): void => {
    this.setState({ hasError: false, errorMessage: '' });
  };

  render(): React.ReactNode {
    if (!this.state.hasError) {
      return this.props.children;
    }

    return (
      <div className="flex min-h-screen items-center justify-center surface-60 p-6 text-slate-900 dark:text-slate-100">
        <div className="w-full max-w-md rounded-3xl surface-30 accent-10-define p-8 text-center animate-modal-in">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-500/15 text-rose-600 dark:text-rose-400">
            <AlertTriangle className="h-6 w-6" />
          </div>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white mb-2">
            Something went wrong
          </h2>
          <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400 mb-6">
            {this.state.errorMessage}
          </p>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="hover-cta flex min-h-[40px] w-full sm:w-auto items-center justify-center gap-2 rounded-full bg-brand-600 px-5 py-2 text-xs font-semibold text-white shadow-md hover:bg-brand-500"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Reload App</span>
            </button>
            <button
              type="button"
              onClick={() => {
                this.handleReset();
                window.location.href = '/';
              }}
              className="hover-chip flex min-h-[40px] w-full sm:w-auto items-center justify-center gap-2 rounded-full border border-slate-200 bg-white px-5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              <Home className="h-3.5 w-3.5" />
              <span>Go to Dashboard</span>
            </button>
          </div>
        </div>
      </div>
    );
  }
}
