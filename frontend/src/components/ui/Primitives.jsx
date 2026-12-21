import React from 'react';
import { AlertTriangle, Inbox, ChevronLeft, ChevronRight } from 'lucide-react';
import clsx from 'clsx';

export function Card({ children, className = '' }) {
  return (
    <div
      className={clsx(
        'bg-white border border-borderSubtle rounded-xl shadow-[0_1px_3px_rgba(15,23,42,0.05)]',
        className
      )}
    >
      {children}
    </div>
  );
}

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  className = '',
  disabled = false,
  type = 'button',
  ...props
}) {
  const variants = {
    primary: 'bg-primary text-white hover:bg-blue-700 shadow-sm disabled:bg-blue-300',
    secondary:
      'bg-white text-textPrimary border border-borderSubtle hover:bg-slate-50 shadow-[0_1px_2px_rgba(15,23,42,0.04)]',
    danger: 'bg-danger text-white hover:bg-red-700 shadow-sm disabled:bg-red-300',
    ghost: 'bg-transparent text-textSecondary hover:bg-slate-100 hover:text-textPrimary',
  };
  const sizes = {
    sm: 'px-3 py-1.5 text-xs',
    md: 'px-4 py-2 text-sm',
    lg: 'px-5 py-2.5 text-base',
  };
  return (
    <button
      type={type}
      disabled={disabled}
      className={clsx(
        'inline-flex items-center justify-center gap-2 font-medium rounded-lg transition-all focus-visible:outline-none disabled:cursor-not-allowed',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function PredictionBadge({ label }) {
  // Never use green to imply an ML prediction is verified truth
  const styles = {
    'Likely Real': {
      badge: 'bg-blue-50 text-blue-700 border-blue-200',
      dot: 'bg-blue-600',
    },
    'Potentially Fake': {
      badge: 'bg-red-50 text-red-700 border-red-200',
      dot: 'bg-red-600',
    },
    'Likely Fake': {
      badge: 'bg-red-50 text-red-700 border-red-200',
      dot: 'bg-red-600',
    },
    Uncertain: {
      badge: 'bg-amber-50 text-amber-800 border-amber-200',
      dot: 'bg-amber-500',
    },
    Failed: {
      badge: 'bg-slate-100 text-slate-600 border-slate-300',
      dot: 'bg-slate-400',
    },
  };
  const cfg = styles[label] || {
    badge: 'bg-slate-100 text-slate-700 border-slate-200',
    dot: 'bg-slate-500',
  };
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border',
        cfg.badge
      )}
    >
      <span className={clsx('w-1.5 h-1.5 rounded-full', cfg.dot)} />
      {label || 'Unknown'}
    </span>
  );
}

export function VerificationBadge({ status }) {
  const styles = {
    'Supporting Fact-Check Evidence Found': 'bg-green-50 text-green-700 border-green-200',
    'Supporting Evidence Found': 'bg-green-50 text-green-700 border-green-200',
    'Supporting Evidence': 'bg-green-50 text-green-700 border-green-200',
    'Contradictory Fact-Check Evidence Found': 'bg-red-50 text-red-700 border-red-200',
    'Contradicting Evidence Found': 'bg-red-50 text-red-700 border-red-200',
    'Contradicting Evidence': 'bg-red-50 text-red-700 border-red-200',
    'Conflicting Fact-Check Evidence': 'bg-amber-50 text-amber-800 border-amber-200',
    'Mixed Evidence': 'bg-amber-50 text-amber-800 border-amber-200',
    'Related News Found': 'bg-indigo-50 text-indigo-700 border-indigo-200',
    'Insufficient Evidence': 'bg-slate-100 text-slate-700 border-slate-200',
    'No Matching Evidence': 'bg-slate-100 text-slate-700 border-slate-200',
    'Verification Service Unavailable': 'bg-amber-50 text-amber-800 border-amber-200',
    'Verification Unavailable': 'bg-amber-50 text-amber-800 border-amber-200',
    'Verification Disabled': 'bg-slate-50 text-slate-500 border-slate-200',
    'Not Requested': 'bg-slate-50 text-slate-500 border-slate-200',
  };
  return (
    <span
      className={clsx(
        'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border',
        styles[status] || 'bg-slate-100 text-slate-700 border-slate-200'
      )}
    >
      {status || 'Not Requested'}
    </span>
  );
}

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-5 mb-6 border-b border-borderSubtle">
      <div>
        <h1 className="text-2xl font-semibold text-navy tracking-tight">{title}</h1>
        {subtitle && <p className="text-sm text-textSecondary mt-1">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2 flex-wrap">{actions}</div>}
    </div>
  );
}

export function StatCard({ title, value, icon: Icon, hint }) {
  return (
    <Card className="p-5 hover:border-slate-300 transition-colors">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-textSecondary">
          {title}
        </span>
        {Icon && (
          <div className="w-8 h-8 rounded-lg bg-blue-50 text-primary flex items-center justify-center shrink-0">
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>
      <div className="mt-3 text-2xl font-bold text-navy tracking-tight">{value}</div>
      {hint && <p className="mt-1 text-xs text-textSecondary">{hint}</p>}
    </Card>
  );
}

export function LoadingSkeleton({ rows = 4 }) {
  return (
    <div className="space-y-3 animate-pulse" role="status" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-12 bg-slate-200/70 rounded-lg" />
      ))}
    </div>
  );
}

export function EmptyState({ title = 'No records found', description, action }) {
  return (
    <Card className="p-10 text-center">
      <div className="w-12 h-12 rounded-full bg-slate-100 text-slate-400 flex items-center justify-center mx-auto mb-3">
        <Inbox className="w-6 h-6" />
      </div>
      <h3 className="text-base font-semibold text-navy">{title}</h3>
      {description && (
        <p className="text-sm text-textSecondary mt-1 max-w-md mx-auto">{description}</p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </Card>
  );
}

export function ErrorState({ message = 'Unable to load data.', onRetry }) {
  return (
    <Card className="p-8 text-center border-red-200 bg-red-50/30">
      <AlertTriangle className="w-9 h-9 text-danger mx-auto mb-2" />
      <h3 className="text-base font-semibold text-navy">Something went wrong</h3>
      <p className="text-sm text-textSecondary mt-1">{message}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry} className="mt-4">
          Try Again
        </Button>
      )}
    </Card>
  );
}

export function ConfirmDialog({ open, title, message, confirmLabel = 'Confirm', onConfirm, onCancel }) {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <Card className="max-w-md w-full p-6 shadow-xl">
        <h3 className="text-lg font-semibold text-navy">{title}</h3>
        <p className="text-sm text-textSecondary mt-2">{message}</p>
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
          <Button variant="danger" onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </Card>
    </div>
  );
}

export function Pagination({ pagination, onPageChange }) {
  if (!pagination || pagination.totalPages <= 1) return null;
  const { page, totalPages, total } = pagination;
  return (
    <div className="flex items-center justify-between px-4 py-3 border-t border-borderSubtle text-sm text-textSecondary bg-slate-50/50">
      <span>
        Page <strong className="text-navy">{page}</strong> of {totalPages} ({total} total)
      </span>
      <div className="flex items-center gap-2">
        <Button
          variant="secondary"
          size="sm"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          <ChevronLeft className="w-4 h-4" /> Prev
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
        >
          Next <ChevronRight className="w-4 h-4" />
        </Button>
      </div>
    </div>
  );
}
