import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/useAuth';
import { Shield, ArrowRight } from 'lucide-react';
import toast from 'react-hot-toast';

export default function RegisterPage() {
  const [form, setForm] = useState({ full_name: '', email: '', password: '', confirm_password: '' });
  const [loading, setLoading] = useState(false);
  const { register } = useAuth();

  const handleSubmit = async (e) => {
    e.preventDefault();
    // Give immediate feedback here. The API repeats the check for every client.
    if (form.password !== form.confirm_password) {
      toast.error('Passwords do not match.');
      return;
    }
    setLoading(true);
    try {
      // The server assigns USER and starts the session that triggers the route redirect.
      await register(form);
      toast.success('Account created successfully!');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  const update = (k, v) => setForm(prev => ({ ...prev, [k]: v }));

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-slate-950">
      <div className="w-full max-w-md">
        <div className="flex items-center gap-3 mb-10">
          <div className="w-10 h-10 shrink-0 bg-brand-600 rounded-xl flex items-center justify-center">
            <Shield size={22} className="text-white" />
          </div>
          <span className="font-display font-bold text-white text-lg">DegreeGuard
            <span className="block text-sm font-normal text-slate-400">Academic Certificate Verification System</span>
          </span>
        </div>

        <h1 className="font-display text-2xl font-bold text-white mb-1">Create an account</h1>
        <p className="text-slate-400 mb-8">Register to verify certificates and view your history.</p>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label htmlFor="full_name" className="label-text">Full Name</label>
            <input id="full_name" autoComplete="name" value={form.full_name} onChange={e => update('full_name', e.target.value)} className="input-field" placeholder="Your full name" required />
          </div>
          <div>
            <label htmlFor="email" className="label-text">Email</label>
            <input type="email" id="email" autoComplete="email" value={form.email} onChange={e => update('email', e.target.value)} className="input-field" placeholder="you@example.com" required />
          </div>
          <div>
            <label htmlFor="password" className="label-text">Password</label>
            <input type="password" id="password" autoComplete="new-password" value={form.password} onChange={e => update('password', e.target.value)} className="input-field" placeholder="Min 8 characters" required minLength={8} />
          </div>
          <div>
            <label className="label-text" htmlFor="confirm_password">Confirm password</label>
            <input id="confirm_password" type="password" autoComplete="new-password" value={form.confirm_password} onChange={e => update('confirm_password', e.target.value)} className="input-field" required />
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2">
            {loading ? 'Creating account…' : <><span>Create Account</span><ArrowRight size={16} /></>}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-400">
          Already have an account? <Link to="/login" className="text-brand-400 hover:text-brand-300 font-medium">Sign in</Link>
        </p>
      </div>
    </div>
  );
}
