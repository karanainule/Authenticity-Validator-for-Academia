import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../utils/api';

const currentYear = new Date().getFullYear();

function messageFor(error) {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    const field = detail[0].loc.at(-1).replaceAll('_', ' ');
    return field + ' — ' + detail[0].msg;
  }
  return 'Unable to save. Check the connection and try again.';
}

/** Edit a selected record or start a new one with the same controlled fields. */
export default function CertificateForm({ certificate, onSave, onCancel }) {
  const [form, setForm] = useState({
    certificate_number: certificate?.certificate_number ?? '',
    student_name: certificate?.student_name ?? '',
    institution_id: certificate?.institution_id ?? '',
    course_name: certificate?.course_name ?? '',
    year_of_passing: certificate?.year_of_passing ?? '',
    student_roll_number: certificate?.student_roll_number ?? '',
    cgpa: certificate?.cgpa ?? '',
  });
  const [institutions, setInstitutions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [adding, setAdding] = useState(false);
  const [issuer, setIssuer] = useState({ name: '', code: '', type: 'university' });

  useEffect(() => {
    const controller = new AbortController();
    async function loadInstitutions() {
      try {
        // The admin list is paginated. An existing issuer may be on a later page.
        const options = [];
        let page = 1;
        while (true) {
          const { data } = await api.get('/institutions/', {
            params: { page, limit: 100 }, signal: controller.signal,
          });
          options.push(...data.institutions);
          if (options.length >= data.total || !data.institutions.length) break;
          page++;
        }
        setInstitutions(options);
      } catch {
        if (!controller.signal.aborted) setError('Could not load institutions. Reopen the form to retry.');
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    loadInstitutions();
    return () => controller.abort();
  }, []);

  function update(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function addInstitution(event) {
    event.preventDefault();
    if (!issuer.name.trim() || !issuer.code.trim()) {
      setError('Enter the institution name and code.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const { data } = await api.post('/institutions/', issuer);
      // Select the new issuer without clearing certificate details already entered.
      setInstitutions([...institutions, data.institution]);
      setForm({ ...form, institution_id: data.institution.id });
      setAdding(false);
      setIssuer({ name: '', code: '', type: 'university' });
      toast.success('Institution added');
    } catch (err) {
      setError(messageFor(err));
    } finally {
      setSaving(false);
    }
  }

  const selected = institutions.find(item => item.id === form.institution_id);

  // Approval is saved immediately and applies to all certificates from this issuer.
  async function changeApproval() {
    const approve = !selected.is_verified;
    const action = approve ? 'Approve ' : 'Withdraw verification approval for ';
    if (!window.confirm(action + selected.name + ' (' + selected.code + ')?')) return;
    setSaving(true);
    setError('');
    try {
      const { data } = await api.patch('/institutions/' + selected.id + '/status', { is_verified: approve });
      setInstitutions(institutions.map(item => item.id === selected.id ? data.institution : item));
      toast.success(approve ? 'Institution approved' : 'Approval withdrawn');
    } catch (err) {
      setError(messageFor(err));
    } finally {
      setSaving(false);
    }
  }

  async function submit(event) {
    event.preventDefault();
    if (!form.certificate_number.trim() || !form.student_name.trim() || !form.course_name.trim()) {
      setError('Enter a certificate number, student name and course.');
      return;
    }
    // Convert numeric strings for the API. An empty CGPA is distinct from zero.
    const payload = {
      ...form,
      year_of_passing: Number(form.year_of_passing),
      student_roll_number: form.student_roll_number.trim() || null,
      cgpa: form.cgpa === '' ? null : Number(form.cgpa),
    };
    setSaving(true);
    setError('');
    try {
      if (certificate) await api.put('/certificates/' + certificate.id, payload);
      else await api.post('/certificates/', payload);
      toast.success(certificate ? 'Certificate updated' : 'Certificate added');
      onSave();
    } catch (err) {
      setError(messageFor(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="card p-5 sm:p-6 space-y-5 max-w-4xl">
      <h1 className="font-display text-xl font-bold text-white">{certificate ? 'Edit Certificate' : 'Add Certificate'}</h1>
      {error && <p role="alert" className="text-red-400 text-sm">{error}</p>}
      {adding && (
        <form onSubmit={addInstitution} className="rounded-lg border border-slate-700 p-4 space-y-4">
          <h2 className="font-semibold text-white">New institution</h2>
          <fieldset disabled={saving} className="grid gap-4 sm:grid-cols-2">
            <label className="label-text sm:col-span-2">Institution name
              <input className="input-field mt-1" value={issuer.name} onChange={e => setIssuer({ ...issuer, name: e.target.value })} maxLength={500} required />
            </label>
            <label className="label-text">Institution code
              <input className="input-field mt-1" value={issuer.code} onChange={e => setIssuer({ ...issuer, code: e.target.value })} maxLength={50} required />
            </label>
            <label className="label-text">Institution type
              <select className="input-field mt-1" value={issuer.type} onChange={e => setIssuer({ ...issuer, type: e.target.value })}>
                <option value="university">University</option>
                <option value="college">College</option>
                <option value="institute">Institute</option>
                <option value="polytechnic">Polytechnic</option>
              </select>
            </label>
            <div className="flex flex-wrap gap-2 sm:col-span-2">
              <button className="btn-primary">{saving ? 'Saving…' : 'Save institution'}</button>
              <button type="button" className="btn-ghost" onClick={() => { setAdding(false); setError(''); }}>Cancel</button>
            </div>
          </fieldset>
        </form>
      )}
      <form onSubmit={submit}>
        <fieldset disabled={adding || saving || loading} className="grid sm:grid-cols-2 gap-4 disabled:opacity-60">
          <label className="label-text">Certificate number
            <input className="input-field mt-1" name="certificate_number" value={form.certificate_number} onChange={update} maxLength={100} required />
          </label>
          <label className="label-text">Student name
            <input className="input-field mt-1" name="student_name" value={form.student_name} onChange={update} maxLength={255} required />
          </label>
          <div className="sm:col-span-2">
            <div className="flex justify-between items-center gap-2 mb-1">
              <label className="label-text" htmlFor="institution">Institution</label>
              <button type="button" className="text-sm font-medium text-brand-400 hover:text-brand-300" onClick={() => { setAdding(true); setError(''); }}>+ Add institution</button>
            </div>
            <select id="institution" className="input-field" name="institution_id" value={form.institution_id} onChange={update} required>
              <option value="">{loading ? 'Loading institutions…' : 'Select an institution'}</option>
              {institutions.map(i => <option key={i.id} value={i.id}>{i.name} ({i.code})</option>)}
            </select>
            {selected && (
              <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-slate-400">
                <span className="w-full">{selected.name} ({selected.code})</span>
                {selected.is_blacklisted !== false ? (
                  <span className="text-amber-400">Verification unavailable. Review this institution's blacklist status.</span>
                ) : (
                  <>
                    <span>{selected.is_verified ? 'Approved for verification.' : 'Pending approval. Users cannot verify records from this institution yet.'}</span>
                    <button type="button" onClick={changeApproval} className="text-brand-300 underline">
                      {selected.is_verified ? 'Withdraw approval' : 'Approve institution'}
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
          <label className="label-text">Course or degree
            <input className="input-field mt-1" name="course_name" value={form.course_name} onChange={update} maxLength={255} required />
          </label>
          <label className="label-text">Passing year
            <input className="input-field mt-1" name="year_of_passing" type="number" min="1900" max={currentYear} value={form.year_of_passing} onChange={update} required />
          </label>
          <label className="label-text">Roll number (optional)
            <input className="input-field mt-1" name="student_roll_number" maxLength={50} value={form.student_roll_number} onChange={update} />
          </label>
          <label className="label-text">CGPA out of 10 (optional)
            <input className="input-field mt-1" name="cgpa" type="number" min="0" max="10" step="any" value={form.cgpa} onChange={update} />
          </label>
        </fieldset>
        <div className="mt-5 flex flex-wrap gap-3">
          <button disabled={adding || saving || loading} className="btn-primary">
            {saving && !adding ? 'Saving…' : 'Save Certificate'}
          </button>
          <button type="button" className="btn-secondary" disabled={adding || saving} onClick={onCancel}>Cancel</button>
        </div>
      </form>
    </section>
  );
}
