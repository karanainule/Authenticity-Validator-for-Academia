import { useEffect, useState } from 'react';
import api from '../utils/api';
import { useAuth } from '../context/useAuth';
import StatusBadge from '../components/StatusBadge';

const pageSize = 15;

export default function VerificationsPage() {
  const { user } = useAuth();
  // The API scopes the rows. The role here controls the title and requester column.
  const admin = user.role === 'ADMIN';
  const [filters, setFilters] = useState({ status: '', search: '', page: 1 });
  const [rows, setRows] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  function changeFilters(changes) {
    setLoading(true);
    setError(false);
    // A new search starts on page one unless a pagination button supplies a page.
    setFilters({ ...filters, page: 1, ...changes });
  }

  useEffect(() => {
    const controller = new AbortController();
    api.get('/verify/', { params: { ...filters, limit: pageSize }, signal: controller.signal })
      .then(({ data }) => {
        setRows(data.verifications);
        setTotal(data.total);
      })
      .catch(() => { if (!controller.signal.aborted) setError(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    // Cancel obsolete searches so a slower response cannot replace newer results.
    return () => controller.abort();
  }, [filters]);

  return (
    <section className="space-y-6">
      <h1 className="text-2xl font-bold text-white">{admin ? 'Verification History' : 'My History'}</h1>
      <div className="flex flex-col sm:flex-row gap-3">
        <input className="input-field" aria-label="Search history" type="search" placeholder="Number, student or institution"
          value={filters.search} onChange={e => changeFilters({ search: e.target.value })} />
        <select className="input-field sm:w-60 sm:shrink-0" aria-label="Filter by result"
          value={filters.status} onChange={e => changeFilters({ status: e.target.value })}>
          <option value="">All results</option>
          <option value="VERIFIED">Verified</option>
          <option value="DETAILS_MISMATCH">Details mismatch</option>
          <option value="RECORD_NOT_FOUND">Record not found</option>
          <option value="REVOKED">Revoked</option>
        </select>
      </div>
      {loading && <p role="status">Loading history…</p>}
      {error && <p role="alert">Could not load history. <button className="btn-ghost" onClick={() => changeFilters({})}>Retry</button></p>}
      {!loading && !error && rows.length === 0 && <p className="card p-6 text-slate-400">No verifications found.</p>}
      {!loading && !error && rows.length > 0 && (
        <div className="card overflow-x-auto">
          <table className="records" aria-label="Verification history">
            <thead className="text-slate-400">
              <tr>
                <th scope="col">Certificate</th>
                <th scope="col">Student</th>
                <th scope="col">Institution</th>
                {admin && <th scope="col">Requester</th>}
                <th scope="col">Method</th>
                <th scope="col">Result</th>
                <th scope="col">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {rows.map(row => (
                <tr key={row.id}>
                  <td data-label="Certificate">
                    <details>
                      <summary className="cursor-pointer text-brand-300">{row.certificate_number || 'Details'}</summary>
                      <p className="text-xs mt-2">Verification ID {row.id}</p>
                    </details>
                  </td>
                  <td data-label="Student">{row.student_name || '—'}</td>
                  <td data-label="Institution">{row.institution_name || '—'}</td>
                  {admin && <td data-label="Requester">{row.requester_name}</td>}
                  <td data-label="Method">{row.method || '—'}</td>
                  <td data-label="Result"><StatusBadge status={row.verification_status} legacy={!row.method} /></td>
                  <td data-label="Date">{row.created_at ? new Date(row.created_at).toLocaleString() : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!loading && !error && total > pageSize && (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          Page {filters.page} of {Math.ceil(total / pageSize)}
          <button className="btn-ghost" disabled={filters.page <= 1} onClick={() => changeFilters({ page: filters.page - 1 })}>Previous</button>
          <button className="btn-ghost" disabled={filters.page * pageSize >= total} onClick={() => changeFilters({ page: filters.page + 1 })}>Next</button>
        </div>
      )}
    </section>
  );
}
