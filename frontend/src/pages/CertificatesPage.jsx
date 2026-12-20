import { useEffect, useState } from 'react';
import { Plus, Search } from 'lucide-react';
import toast from 'react-hot-toast';
import CertificateForm from '../components/CertificateForm';
import StatusBadge from '../components/StatusBadge';
import api from '../utils/api';

const pageSize = 20;
const initialFilters = { search: '', status: '', page: 1 };

function institutionLabel(cert) {
  return cert.institution_code ? cert.institution_name + ' (' + cert.institution_code + ')' : cert.institution_name;
}

export default function CertificatesPage() {
  const [certificates, setCertificates] = useState([]);
  const [total, setTotal] = useState(0);
  const [filters, setFilters] = useState(initialFilters);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState(null);
  const [showForm, setShowForm] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    async function loadCertificates() {
      try {
        const { data } = await api.get('/certificates/', {
          params: { ...filters, limit: pageSize }, signal: controller.signal,
        });
        setCertificates(data.certificates);
        setTotal(data.total);
      } catch {
        if (!controller.signal.aborted) setError('Could not load certificates.');
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    loadCertificates();
    // Cancel the previous page request when the search or filters change.
    return () => controller.abort();
  }, [filters]);

  // Reuse the filter-driven query after a write so the total and page stay in sync.
  function refresh(changes = {}) {
    setLoading(true);
    setError('');
    setFilters({ ...filters, ...changes });
  }

  function closePanel() {
    setSelected(null);
    setShowForm(false);
  }

  async function openCertificate(id, edit = false) {
    setBusy(true);
    try {
      // Recheck the current status before offering an edit from an older list row.
      const { data } = await api.get('/certificates/' + id);
      setSelected(data.certificate);
      setShowForm(edit && data.certificate.status === 'ACTIVE');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not open this certificate.');
    } finally {
      setBusy(false);
    }
  }

  async function revoke(cert) {
    const confirmed = window.confirm(
      'Revoke ' + cert.certificate_number + ' for ' + cert.student_name + ' at ' + institutionLabel(cert) +
      '? The record will remain in the registry. This action cannot be undone.'
    );
    if (!confirmed) return;
    setBusy(true);
    try {
      await api.patch('/certificates/' + cert.id + '/revoke');
      toast.success('Certificate revoked');
      // Revocation removes the row from an active-only view and can empty the last page.
      const lastOnPage = filters.status === 'ACTIVE' && certificates.length === 1;
      refresh({ page: lastOnPage ? Math.max(1, filters.page - 1) : filters.page });
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not revoke certificate.');
      // Another administrator may already have revoked this record.
      if (err.response?.status === 409) refresh();
    } finally {
      setBusy(false);
    }
  }

  if (showForm) {
    return (
      <CertificateForm
        certificate={selected}
        onCancel={closePanel}
        onSave={() => { closePanel(); refresh(selected ? { page: 1 } : initialFilters); }}
      />
    );
  }

  if (selected) {
    const fields = [
      ['Certificate number', selected.certificate_number], ['Student name', selected.student_name],
      ['Institution', institutionLabel(selected)], ['Course or degree', selected.course_name],
      ['Passing year', selected.year_of_passing], ['Roll number', selected.student_roll_number],
      ['CGPA', selected.cgpa], ['Status', selected.status],
    ];
    return (
      <section className="card p-6 max-w-4xl space-y-6">
        <h1 className="text-xl text-white font-bold">Certificate details</h1>
        <dl className="grid sm:grid-cols-2 gap-5">
          {fields.map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="label-text">{label}</dt>
              <dd className="break-words">{value ?? '—'}</dd>
            </div>
          ))}
        </dl>
        <div className="flex flex-wrap gap-3">
          <button className="btn-secondary" onClick={closePanel}>Back to certificates</button>
          {selected.status === 'ACTIVE' && <button className="btn-primary" onClick={() => setShowForm(true)}>Edit</button>}
        </div>
      </section>
    );
  }

  let summary = total === 1 ? '1 certificate found' : total + ' certificates found';
  if (loading) summary = 'Loading certificates…';
  if (busy) summary = 'Processing…';
  if (error) summary = 'Registry unavailable';

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-white">Manage Certificates</h1>
          <p className="text-sm text-slate-400 mt-1" role="status">
            {summary}
          </p>
        </div>
        <button disabled={busy} onClick={() => setShowForm(true)} className="btn-primary flex items-center gap-2 text-sm">
          <Plus size={16} /> Add Certificate
        </button>
      </div>
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1 min-w-0">
          <Search size={16} className="absolute left-3 top-3.5 text-slate-500" />
          <input type="search" aria-label="Search certificates" className="input-field pl-10"
            placeholder="Number, student or institution" value={filters.search}
            onChange={e => refresh({ search: e.target.value, page: 1 })} />
        </div>
        <select aria-label="Filter by status" className="input-field sm:w-44 sm:shrink-0" value={filters.status}
          onChange={e => refresh({ status: e.target.value, page: 1 })}>
          <option value="">All statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="REVOKED">Revoked</option>
        </select>
      </div>
      <div className="card overflow-hidden">
        {error ? (
          <p role="alert" className="p-6 text-center text-red-400">
            {error} <button className="btn-ghost" onClick={() => refresh()}>Retry</button>
          </p>
        ) : loading ? (
          <p className="p-8 text-center text-slate-400">Loading…</p>
        ) : certificates.length === 0 ? (
          <p className="p-8 text-center text-slate-400">
            {filters.search || filters.status ? 'No certificates match these filters.' : 'No certificates yet. Add a certificate to get started.'}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="records" aria-label="Certificate registry">
              <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  {['Certificate number', 'Student', 'Institution', 'Course', 'Year', 'Status', 'Actions'].map(label =>
                    <th key={label} scope="col">{label}</th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {certificates.map(cert => (
                  <tr key={cert.id} className="hover:bg-slate-800/30">
                    <td data-label="Certificate number" className="font-mono text-brand-300">{cert.certificate_number}</td>
                    <td data-label="Student">{cert.student_name}</td>
                    <td data-label="Institution" className="text-slate-300">{institutionLabel(cert)}</td>
                    <td data-label="Course">{cert.course_name}</td>
                    <td data-label="Year">{cert.year_of_passing}</td>
                    <td data-label="Status">
                      {['ACTIVE', 'REVOKED'].includes(cert.status)
                        ? <StatusBadge status={cert.status.toLowerCase()} /> : cert.status}
                    </td>
                    <td data-label="Actions">
                      <div className="flex flex-wrap gap-3 font-medium">
                        <button disabled={busy} className="text-brand-300 hover:underline" onClick={() => openCertificate(cert.id)}>View</button>
                        {cert.status === 'ACTIVE' && <>
                          <button disabled={busy} className="hover:underline" onClick={() => openCertificate(cert.id, true)}>Edit</button>
                          <button disabled={busy} className="text-red-400 hover:underline" onClick={() => revoke(cert)}>Revoke</button>
                        </>}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!loading && !error && total > pageSize && (
          <div className="flex flex-wrap items-center justify-between gap-2 p-4 border-t border-slate-800 text-sm">
            Page {filters.page} of {Math.ceil(total / pageSize)}
            <div className="flex gap-2">
              <button disabled={filters.page === 1} className="btn-ghost disabled:opacity-40" onClick={() => refresh({ page: filters.page - 1 })}>Previous</button>
              <button disabled={filters.page * pageSize >= total} className="btn-ghost disabled:opacity-40" onClick={() => refresh({ page: filters.page + 1 })}>Next</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
