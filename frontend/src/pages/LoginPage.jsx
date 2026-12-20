import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/useAuth';
import { Shield, Eye, EyeOff, ArrowRight } from 'lucide-react';
import toast from 'react-hot-toast';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      // Updating the shared profile lets PublicRoute choose the destination by role.
      const user = await login(email, password);
      toast.success(`Welcome back, ${user.full_name}!`);
    } catch (err) {
      // A rejected login stays on this form so the user can correct the credentials.
      toast.error(err.response?.data?.detail || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex">
      {/* Left Panel - Branding */}
      <div className="hidden lg:flex lg:w-1/2 bg-slate-900 items-center justify-center p-12">
        <div className="max-w-lg">
          <div className="w-16 h-16 bg-brand-600 rounded-2xl flex items-center justify-center mb-8 shadow-lg shadow-brand-600/20">
            <Shield size={32} className="text-white" />
          </div>
          <h1 className="font-display text-4xl font-bold text-white mb-4 leading-tight">
            DegreeGuard<br />
            <span className="text-brand-300 text-2xl">Academic Certificate Verification System</span>
          </h1>
          <p className="text-slate-400 text-lg leading-relaxed mb-8">
            Check academic certificate details against records from approved institutions.
          </p>
          <div className="space-y-3">
            {['Manual verification', 'Image text extraction with Tesseract', 'Editable OCR suggestions', 'Personal verification history'].map((f, i) => (
              <div key={i} className="flex items-center gap-3 text-slate-300">
                <div className="w-1.5 h-1.5 bg-brand-500 rounded-full" />
                <span className="text-sm">{f}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Right Panel - Login Form */}
      <div className="flex-1 flex items-center justify-center p-6 bg-slate-950">
        <div className="w-full max-w-md">
          <div className="lg:hidden flex items-center gap-3 mb-10">
            <div className="w-10 h-10 shrink-0 bg-brand-600 rounded-xl flex items-center justify-center">
              <Shield size={22} className="text-white" />
            </div>
            <span className="font-display font-bold text-white text-lg">DegreeGuard
              <span className="block text-sm font-normal text-slate-400">Academic Certificate Verification System</span>
            </span>
          </div>

          <h2 className="font-display text-2xl font-bold text-white mb-1">Sign in to your account</h2>
          <p className="text-slate-400 mb-8">Enter your email address and password.</p>

          {new URLSearchParams(window.location.search).has('expired') && (
            <p role="alert" className="mb-4 text-sm text-amber-400">Session ended. Please sign in again.</p>
          )}
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label htmlFor="email" className="label-text">Email address</label>
              <input id="email" autoComplete="email" type="email" value={email} onChange={e => setEmail(e.target.value)} className="input-field" placeholder="you@example.com" required />
            </div>
            <div>
              <label htmlFor="password" className="label-text">Password</label>
              <div className="relative">
                <input id="password" autoComplete="current-password" type={showPw ? 'text' : 'password'} value={password} onChange={e => setPassword(e.target.value)} className="input-field pr-10" placeholder="••••••••" required />
                <button type="button" aria-label={showPw ? "Hide password" : "Show password"} onClick={() => setShowPw(!showPw)} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-300">
                  {showPw ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2">
              {loading ? 'Signing in…' : <><span>Sign In</span><ArrowRight size={16} /></>}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-400">
            Don't have an account? <Link to="/register" className="text-brand-400 hover:text-brand-300 font-medium">Register</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
