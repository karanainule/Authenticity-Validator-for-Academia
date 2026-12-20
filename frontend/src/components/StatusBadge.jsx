import { CheckCircle, XCircle, AlertTriangle, HelpCircle } from 'lucide-react';

// Certificate rows pass active or revoked. Verification history uses the API result codes.
const statuses = {
  active: { style: 'badge-verified', icon: CheckCircle, label: 'Active' },
  revoked: { style: 'badge-revoked', icon: XCircle, label: 'Revoked' },
  VERIFIED: { style: 'badge-verified', icon: CheckCircle, label: 'Verified' },
  DETAILS_MISMATCH: { style: 'badge-mismatch', icon: AlertTriangle, label: 'Details mismatch' },
  RECORD_NOT_FOUND: { style: 'badge-missing', icon: HelpCircle, label: 'Record not found' },
  REVOKED: { style: 'badge-revoked', icon: XCircle, label: 'Revoked' },
};

export default function StatusBadge({ status, size = 'sm', legacy = false }) {
  const config = statuses[status];
  // Preserve older labels even if their spelling resembles a current result.
  if (legacy || !config) {
    return <span className="badge-missing">Legacy · {status || 'Unknown'}</span>;
  }
  const Icon = config.icon;
  return (
    <span className={config.style + (size === 'lg' ? ' px-3 py-1 text-sm' : '')}>
      <Icon size={size === 'lg' ? 16 : 12} className="mr-1" />
      {config.label}
    </span>
  );
}
