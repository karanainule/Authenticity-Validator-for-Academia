import axios from 'axios';

// Only development has a loopback fallback. Vite validates the release URL at build time.
const apiUrl = import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? 'http://127.0.0.1:8000/api' : '');

if (import.meta.env.DEV && !['localhost', '127.0.0.1'].includes(new URL(apiUrl).hostname)) {
  throw new Error('Development requires a local VITE_API_URL.');
}

// Let Axios choose JSON for objects and the browser set the boundary for FormData.
const api = axios.create({ baseURL: apiUrl });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  // An old session must not accompany a new login or registration attempt.
  if (token && !['/auth/login', '/auth/register'].includes(config.url)) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const token = localStorage.getItem('token');
    // A late 401 from an earlier session must not sign out a newly authenticated user.
    if (err.response?.status === 401 && token && err.config.headers.Authorization === `Bearer ${token}`) {
      localStorage.removeItem('token');
      window.location.replace('/login?expired=1');
    }
    return Promise.reject(err);
  }
);

export default api;
