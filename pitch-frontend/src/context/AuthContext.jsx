import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { tokenStore } from "../api/client";
import { authApi } from "../api/pitch";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  useEffect(() => {
    const onLogout = () => setUser(null);
    window.addEventListener("ps:logout", onLogout);
    if (!tokenStore.get()) {
      setReady(true);
    } else {
      authApi.me().then(setUser).catch(() => tokenStore.clear()).finally(() => setReady(true));
    }
    return () => window.removeEventListener("ps:logout", onLogout);
  }, []);

  const handleAuth = (data) => {
    tokenStore.set(data.access_token);
    setUser(data.user);
    return data.user;
  };

  const value = useMemo(
    () => ({
      user,
      ready,
      login: async (email, password) => handleAuth(await authApi.login({ email, password })),
      signup: async (body) => handleAuth(await authApi.signup(body)),
      refresh: async () => setUser(await authApi.me()),
      logout,
    }),
    [user, ready, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);

export const homeFor = (user) => (user?.role === "investor" ? "/investor" : user?.role === "admin" ? "/admin" : "/founder");
