import { Link } from 'react-router-dom';
import { Shield, Search, FileCheck, AlertTriangle, ChevronRight } from 'lucide-react';

export default function HomePage() {
  return (
    <div className="min-h-screen bg-slate-950">
      {/* Nav */}
      <nav className="border-b border-slate-800/50 bg-slate-950/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-3 sm:px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-1 sm:gap-3">
            <div className="w-9 h-9 bg-brand-600 rounded-lg flex items-center justify-center">
              <Shield size={20} className="text-white" />
            </div>
            <span className="font-display font-bold text-white">DegreeGuard</span>
          </div>
          <div className="flex items-center gap-1 sm:gap-3">
            <Link to="/login" className="btn-ghost px-2 sm:px-3 text-sm">Sign In</Link>
            <Link to="/register" className="btn-primary px-3 sm:px-5 text-sm">Get Started</Link>
          </div>
        </div>
      </nav>

      <section className="max-w-4xl mx-auto px-4 py-14 sm:py-20 text-center">
        <h1 className="text-3xl sm:text-5xl md:text-6xl font-bold text-white mb-6 leading-tight">
          Academic Certificate <span className="text-brand-400">Verification System</span>
        </h1>
        <p className="text-lg text-slate-400 max-w-2xl mx-auto mb-10 leading-relaxed">
          Enter the details or upload an image. DegreeGuard compares the confirmed certificate number, student name and institution with registered records.
        </p>
        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <Link to="/register" className="btn-primary text-base px-8 py-3 flex items-center gap-2">
            Start Verifying <ChevronRight size={18} />
          </Link>
          <Link to="/login" className="btn-secondary text-base px-8 py-3">
            Sign In
          </Link>
        </div>
      </section>

      {/* Features */}
      <section className="py-12 border-t border-slate-800/50">
        <div className="max-w-6xl mx-auto px-4">
          <h2 className="font-display text-2xl md:text-3xl font-bold text-white text-center mb-4">How it works</h2>
          <p className="text-slate-400 text-center max-w-lg mx-auto mb-8">Three steps to compare a certificate with records from an approved institution.</p>
          <div className="grid md:grid-cols-3 gap-6">
            {[
              { icon: Search, title: 'Enter or extract', desc: 'Enter the details manually or read a JPG or PNG image with Tesseract OCR.', style: 'bg-brand-500/10 text-brand-300' },
              { icon: FileCheck, title: 'Review and confirm', desc: 'Correct any reading errors and select the issuing institution before submitting.', style: 'bg-emerald-500/10 text-emerald-400' },
              { icon: AlertTriangle, title: 'Read the result', desc: 'See whether the record matches, differs, is missing or has been revoked. A missing record alone cannot establish fraud.', style: 'bg-amber-500/10 text-amber-400' },
            ].map(step => (
              <div key={step.title} className="card p-6">
                <div className={'w-11 h-11 rounded-xl flex items-center justify-center mb-4 ' + step.style}>
                  <step.icon size={22} />
                </div>
                <h3 className="font-semibold text-white text-lg mb-2">{step.title}</h3>
                <p className="text-slate-400 text-sm leading-relaxed">{step.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-800 p-6 text-center text-sm text-slate-400">
        DegreeGuard checks registry details. A match cannot establish that an image is genuine.
      </footer>
    </div>
  );
}
