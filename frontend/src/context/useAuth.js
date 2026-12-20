import { createContext, useContext } from 'react';

export const AuthContext = createContext(null);

/** Access the session owned by the nearest AuthProvider. */
export function useAuth() {
  return useContext(AuthContext);
}
