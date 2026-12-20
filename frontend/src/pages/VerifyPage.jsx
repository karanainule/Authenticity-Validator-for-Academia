import { useEffect, useState } from 'react';
import { Search, Upload } from 'lucide-react';
import api from '../utils/api';
import StatusBadge from '../components/StatusBadge';

const emptyForm = { certificate_number: '', student_name: '', institution_id: '' };

function errorMessage(err) {
  const detail = err.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (err.response?.status === 422) return 'Check the required fields and try again.';
  return 'Could not reach DegreeGuard. Please try again.';
}

export default function VerifyPage() {
  const [method, setMethod] = useState('MANUAL');
  const [form, setForm] = useState(emptyForm);
  const [institutions, setInstitutions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [file, setFile] = useState(null);
  const [suggestions, setSuggestions] = useState(null);
  // Track issuer loading separately from the upload and verification requests.
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    api.get('/verify/institutions', { signal: controller.signal })
      .then(({ data }) => setInstitutions(data.institutions))
      .catch(() => {
        if (!controller.signal.aborted) setError('Could not load institutions. Refresh to retry.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  const selected = institutions.find(item => item.id === form.institution_id);

  // Clear the previous document and result when starting over or switching methods.
  function reset(nextMethod) {
    if (busy || loading) return;
    setMethod(nextMethod);
    setForm(emptyForm);
    setFile(null);
    setSuggestions(null);
    setResult(null);
    if (institutions.length) setError('');
  }

  function update(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function extract(event) {
    event.preventDefault();
    if (busy) return;
    // Reject obvious mistakes early. The backend also checks the actual image bytes.
    if (!file || !/\.(png|jpe?g)$/i.test(file.name) || !['image/png', 'image/jpeg'].includes(file.type)) {
      setError('Choose a JPG, JPEG or PNG image.');
      return;
    }
    if (!file.size || file.size > 10 * 1024 * 1024) {
      setError('Choose a non-empty image up to 10 MB.');
      return;
    }
    // FastAPI expects the image in the multipart field named document.
    const body = new FormData();
    body.append('document', file);
    setBusy(true);
    setError('');
    try {
      const { data } = await api.post('/verify/upload', body);
      // Keep the OCR suggestions separate so users can edit the form before saving.
      setSuggestions(data);
      setForm({
        certificate_number: data.certificate_number,
        student_name: data.student_name,
        institution_id: data.institution_id,
      });
      setFile(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function verify(event) {
    event.preventDefault();
    if (busy) return;
    if (!form.certificate_number.trim() || !form.student_name.trim() || !form.institution_id) {
      setError('Enter the certificate number, student full name and institution.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      // Only confirmation creates a history entry, regardless of the input method.
      const { data } = await api.post('/verify/quick', { ...form, method });
      setResult(data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Verify Certificate</h1>
        <p className="mt-1 text-sm text-slate-400">Compare certificate details with the DegreeGuard registry.</p>
      </div>
      <div className="grid sm:grid-cols-2 gap-3">
        <button disabled={busy || loading} aria-pressed={method === 'MANUAL'} onClick={() => reset('MANUAL')}
          className={method === 'MANUAL' ? 'btn-primary' : 'btn-secondary'}>
          <Search size={16} className="inline mr-2" />Manual Verification
        </button>
        <button disabled={busy || loading} aria-pressed={method === 'OCR'} onClick={() => reset('OCR')}
          className={method === 'OCR' ? 'btn-primary' : 'btn-secondary'}>
          <Upload size={16} className="inline mr-2" />Upload Certificate
        </button>
      </div>
      {error && <p role="alert" className="text-red-400">{error}</p>}
      {loading ? <p role="status">Loading institutions…</p> : result ? (
        <div role="status" className="card p-4 sm:p-6 space-y-4">
          <h2 className="text-lg text-white font-semibold">Verification Result</h2>
          <StatusBadge status={result.status} size="lg" />
          <p>{result.message}</p>
          <p className="text-xs break-all text-slate-400">Verification ID {result.verification_id}</p>
          <button className="btn-primary" onClick={() => reset(method)}>Verify Another Certificate</button>
        </div>
      ) : !institutions.length ? (
        !error && <p className="card p-4 sm:p-6">No approved institutions are available. Contact an administrator.</p>
      ) : method === 'OCR' && !suggestions ? (
        <form onSubmit={extract} className="card p-4 sm:p-6 space-y-4">
          <label className="label-text">Certificate image
            <input type="file" accept=".jpg,.jpeg,.png" required disabled={busy}
              onChange={e => { setFile(e.target.files[0]); setError(''); }}
              className="input-field mt-2 file:mr-3 file:rounded file:border-0 file:bg-brand-600 file:p-2 file:text-white" />
          </label>
          <p className="text-sm text-slate-400">JPG, JPEG or PNG up to 10 MB and 20 megapixels. PDFs are unsupported. You can review and correct the extracted text before verification.</p>
          <button className="btn-primary" disabled={busy || !file}>{busy ? 'Reading image…' : 'Extract Details'}</button>
          {error && <button className="btn-ghost" type="button" onClick={() => reset('MANUAL')}>Enter manually</button>}
        </form>
      ) : (
        <form onSubmit={verify} className="card p-4 sm:p-6 space-y-5">
          {suggestions && (
            <div className="text-sm text-brand-300">
              <h2 className="font-semibold text-white text-lg mb-1">Review extracted details</h2>
              Check all three fields and correct any mistakes. Nothing has been verified yet.
              {suggestions.institution_name && !suggestions.institution_id && (
                <p className="mt-2 break-words">OCR read “{suggestions.institution_name}”. Select the correct institution below.</p>
              )}
            </div>
          )}
          <fieldset className="space-y-5" disabled={busy}>
            <label className="block label-text">Certificate number
              <input className="input-field mt-1" name="certificate_number" value={form.certificate_number} onChange={update} maxLength={100} required />
            </label>
            <label className="block label-text">Student full name
              <input className="input-field mt-1" name="student_name" value={form.student_name} onChange={update} maxLength={255} required />
            </label>
            <div>
              <label className="block label-text" htmlFor="institution">Institution</label>
              <select id="institution" className="input-field mt-1" name="institution_id" value={form.institution_id} onChange={update} required>
                <option value="">Select an institution</option>
                {institutions.map(i => <option key={i.id} value={i.id}>{i.name} ({i.code})</option>)}
              </select>
              {selected && <p className="mt-2 text-sm text-slate-400">{selected.name} ({selected.code})</p>}
            </div>
            <button className="btn-primary" disabled={busy}>{busy ? 'Verifying…' : 'Verify Certificate'}</button>
          </fieldset>
        </form>
      )}
    </section>
  );
}
