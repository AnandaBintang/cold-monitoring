import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, errorMessage, setToken, setUnauthorizedHandler, type Schemas } from "../api/client";

export type User = Schemas["UserOut"];
export type Role = "ADMINISTRATOR" | "OPERATOR" | "MANAJER";

type Session = { token: string; user: User; expiresAt: string };
const STORAGE_KEY = "coldchain.session";

interface AuthValue {
  user: User | null;
  login: (username: string, password: string) => Promise<string | null>;
  logout: () => void;
  hasRole: (...roles: Role[]) => boolean;
}

const AuthContext = createContext<AuthValue | null>(null);

// sessionStorage (per tab) dipakai agar sesi tidak bertahan setelah tab ditutup.
function loadSession(): Session | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const s = JSON.parse(raw) as Session;
    return new Date(s.expiresAt).getTime() > Date.now() ? s : null;
  } catch {
    return null;
  }
}

function saveSession(s: Session | null) {
  try {
    if (s) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(s));
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    /* penyimpanan tidak tersedia: sesi hanya hidup di memori */
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => {
    const s = loadSession();
    setToken(s?.token ?? null);
    return s;
  });

  const logout = useCallback(() => {
    setToken(null);
    saveSession(null);
    setSession(null);
  }, []);

  useEffect(() => setUnauthorizedHandler(logout), [logout]);

  const login = useCallback(async (username: string, password: string) => {
    const { data, error } = await api.POST("/api/v1/auth/login", { body: { username, password } });
    if (!data) return errorMessage(error, "Login gagal. Coba lagi.");
    const s = { token: data.access_token, user: data.user, expiresAt: data.expires_at };
    setToken(s.token);
    saveSession(s);
    setSession(s);
    return null;
  }, []);

  const value = useMemo<AuthValue>(() => ({
    user: session?.user ?? null,
    login,
    logout,
    hasRole: (...roles) => !!session && roles.includes(session.user.role as Role),
  }), [session, login, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth harus dipakai di dalam AuthProvider");
  return ctx;
}
