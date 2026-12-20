import { useEffect, useState } from 'react';
import { Building2, GraduationCap, FileCheck } from 'lucide-react';
import api from '../utils/api';
import StatusBadge from '../components/StatusBadge';

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    // Fetch registry-wide counts from the server, independent of history pagination.
    api.get('/dashboard/stats', { signal: controller.signal })
      .then(({ data }) => setStats(data))
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, []);

  if (error) return <p role="alert">Could not load dashboard statistics. Refresh to retry.</p>;
  if (!stats) return <p>Loading dashboard…</p>;

  // Older outcomes contribute to the total without being reclassified as current results.
  const { overview, results, legacy_count } = stats;
  const cards = [
    { label: 'Institutions', icon: Building2, count: overview.total_institutions },
    { label: 'Certificates', icon: GraduationCap, count: overview.total_certificates },
    { label: 'Verifications', icon: FileCheck, count: overview.total_verifications },
  ];

  return (
    <section className="space-y-6">
      <h1 className="text-2xl font-bold text-white">Dashboard</h1>
      <div className="grid gap-4 sm:grid-cols-3">
        {cards.map(card => (
          <div className="card p-5" key={card.label}>
            <h2 className="flex items-center gap-2 text-sm text-slate-400">
              <card.icon className="text-brand-400" size={18} /> {card.label}
            </h2>
            <p className="mt-3 text-3xl font-semibold text-white">{card.count}</p>
          </div>
        ))}
      </div>
      <div className="card p-6">
        <h2 className="font-semibold text-white text-lg mb-3">Verification results</h2>
        <dl className="divide-y divide-slate-800">
          {Object.entries(results).map(([status, count]) => (
            <div key={status} className="py-4 flex items-center justify-between">
              <dt><StatusBadge status={status} size="lg" /></dt>
              <dd className="font-mono text-lg">{count}</dd>
            </div>
          ))}
        </dl>
        {legacy_count > 0 && <p className="text-sm text-slate-400">Earlier records with legacy outcomes are included only in the total ({legacy_count}).</p>}
      </div>
      <p className="text-slate-400 text-sm">
        {overview.eligible_institutions} of {overview.total_institutions} institutions are available for verification.
        To review approval, open Manage Certificates, choose Add Certificate and select an institution.
      </p>
    </section>
  );
}
