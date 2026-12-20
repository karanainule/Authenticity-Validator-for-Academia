import { useEffect, useState } from 'react';
import { AuthContext } from './useAuth';
import api from '../utils/api';

/** Share the current server profile and session actions across routes. */
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem('token')));

  useEffect(() => {
    // Discard cached profiles from older versions. Only the API decides the role.
    localStorage.removeItem('user');
    if (!localStorage.getItem('token')) return;

    const controller = new AbortController();
    async function restoreSession() {
      try {
        // A refresh restores the profile from the API using the saved bearer token.
        const { data } = await api.get('/auth/me', { signal: controller.signal });
        setUser(data.user);
      } catch (error) {
        // The interceptor handles expired tokens. A restricted role can also cause a 403.
        if (error.response?.status === 403) localStorage.removeItem('token');
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    restoreSession();
    // Cancel restoration if this provider unmounts while the request is pending.
    return () => controller.abort();
  }, []);

  // Both account creation and login return a token and a profile. Persist only the token.
  async function authenticate(path, credentials) {
    const { data } = await api.post(path, credentials);
    localStorage.setItem('token', data.token);
    setUser(data.user);
    return data.user;
  }

  function login(email, password) {
    return authenticate('/auth/login', { email, password });
  }

  function register(form) {
    return authenticate('/auth/register', form);
  }

  // This clears the browser session. A copied token can remain valid until expiry.
  function logout() {
    localStorage.removeItem('token');
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
