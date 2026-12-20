import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { AuthProvider } from './context/AuthContext';
import { useAuth } from './context/useAuth';
import Layout from './components/Layout';
import HomePage from './pages/HomePage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import DashboardPage from './pages/DashboardPage';
import VerifyPage from './pages/VerifyPage';
import VerificationsPage from './pages/VerificationsPage';
import CertificatesPage from './pages/CertificatesPage';

// Sign-in and wrong-role redirects share the same landing page for each role.
function startPage(user) {
  return user.role === 'ADMIN' ? '/dashboard' : '/verify';
}

/** Require a session and, where specified, the role for this page. */
function ProtectedRoute({ children, role }) {
  const { user, loading } = useAuth();
  // A stored token still needs a profile check before we can choose a route.
  if (loading) return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950">
      <span className="w-10 h-10 border-2 border-brand-500/30 border-t-brand-500 rounded-full animate-spin" />
    </div>
  );
  if (!user) return <Navigate to="/login" replace />;
  if (role && user.role !== role) return <Navigate to={startPage(user)} replace />;
  return <Layout>{children}</Layout>;
}

// Signing in or registering updates the shared user and redirects away from these pages.
function PublicRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (user) return <Navigate to={startPage(user)} replace />;
  return children;
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Toaster
          position="top-right"
          toastOptions={{
            style: { background: '#1e293b', color: '#e2e8f0', border: '1px solid #334155', fontSize: '14px' },
            success: { iconTheme: { primary: '#40c057', secondary: '#1e293b' } },
            error: { iconTheme: { primary: '#fa5252', secondary: '#1e293b' } },
          }}
        />
        <Routes>
          <Route path="/" element={<PublicRoute><HomePage /></PublicRoute>} />
          <Route path="/login" element={<PublicRoute><LoginPage /></PublicRoute>} />
          <Route path="/register" element={<PublicRoute><RegisterPage /></PublicRoute>} />
          <Route path="/dashboard" element={<ProtectedRoute role="ADMIN"><DashboardPage /></ProtectedRoute>} />
          <Route path="/verify" element={<ProtectedRoute role="USER"><VerifyPage /></ProtectedRoute>} />
          <Route path="/verifications" element={<ProtectedRoute><VerificationsPage /></ProtectedRoute>} />
          <Route path="/certificates" element={<ProtectedRoute role="ADMIN"><CertificatesPage /></ProtectedRoute>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
