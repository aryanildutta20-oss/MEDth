export function StatusBadge({ status }: { status: string }) {
  const s = (status || '').toLowerCase();
  let cls = 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-200 dark:border-slate-700';

  if (
    ['paid', 'on duty', 'confirmed', 'completed', 'completed successfully', 'verified', 'active', 'delivered', 'taken', 'received', 'synced', 'doctor reviewed', 'authorized & shared', 'responded'].includes(s)
  ) {
    cls = 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800';
  } else if (
    ['pending', 'scheduled', 'processing', 'in surgery', 'break', 'pending patient consent', 'refund initiated', 'upcoming', 'rescheduled', 'dispatched', 'pending_purchase'].includes(s)
  ) {
    cls = 'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300 border-amber-200 dark:border-amber-800';
  } else if (
    ['unpaid', 'missed', 'cancelled', 'no show', 'revoked', 'rejected', 'declined', 'red_flag', 'referred_archived'].includes(s)
  ) {
    cls = 'bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-300 border-red-200 dark:border-red-800';
  } else if (['refunded', 'off duty', 'skipped', 'closed', 'archived'].includes(s)) {
    cls = 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300 border-blue-200 dark:border-blue-800';
  }

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap ${cls}`}>
      {status}
    </span>
  );
}
