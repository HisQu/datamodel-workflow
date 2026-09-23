import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { parseJsonResponse } from "../utils/apiError";
import { API_BASE } from "../config/api";
import { clearThreadWorkspaceMemory } from "../threads/workspaceMemory";

type AuthContextType = {
  accessToken: string | null;
  userId: string | null;
  permissionLevel: number | null;
  isAuthenticated: boolean;
  authInitialized: boolean;
  login: (login: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  fetchJSON: <T = any>(input: RequestInfo | URL, init?: RequestInit) => Promise<T>;
};

type MeResponse = {
  id: string;
  username: string;
  email: string;
  email_verified: boolean;
  permission_level: number;
};

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function getCookie(name: string): string | null {
  const m = document.cookie.match(
    new RegExp(
      "(^|; )" + name.replace(/([.$?*|{}()\\^])/g, "\\$1") + "=([^;]*)"
    )
  );
  return m ? decodeURIComponent(m[2]) : null;
}

async function refreshAccess(apiBase: string): Promise<string> {
  const csrf = getCookie("csrf_refresh");
  if (!csrf) throw new Error("No CSRF cookie");

  const res = await fetch(`${apiBase}/auth/refresh`, {
    method: "POST",
    headers: { "x-csrf-token": csrf },
    credentials: "include",
  });
  const data = await parseJsonResponse<{ access_token: string }>(res);
  return data.access_token;
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [authInitialized, setAuthInitialized] = useState(false);
  const accessTokenRef = useRef<string | null>(null);
  const refreshInFlightRef = useRef<Promise<string> | null>(null);
  const authEpochRef = useRef(0);
  const isAuthenticated = !!accessToken;
  const [permissionLevel, setPermissionLevel] = useState<number | null>(null);
  const [userId, setUserId] = useState<string | null>(null);

  const setAccessTokenSynced = useCallback((token: string | null) => {
    if (!token) {
      setUserId(null);
      clearThreadWorkspaceMemory();
    }
    accessTokenRef.current = token;
    setAccessToken(token);
  }, []);

  const refreshAccessSingleFlight = useCallback(async (): Promise<string> => {
    if (!refreshInFlightRef.current) {
      const epoch = authEpochRef.current;
      const pending = (async () => {
        const token = await refreshAccess(API_BASE);
        if (authEpochRef.current !== epoch) throw new Error("Authentication changed");
        setAccessTokenSynced(token);
        return token;
      })();
      let tracked: Promise<string>;
      tracked = pending.finally(() => {
        if (refreshInFlightRef.current === tracked) refreshInFlightRef.current = null;
      });
      refreshInFlightRef.current = tracked;
    }
    return refreshInFlightRef.current;
  }, [setAccessTokenSynced]);

  const loadPermissionLevel = useCallback(async (token: string) => {
    const res = await fetch(`${API_BASE}/auth/me`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      credentials: "include",
    });
    const me = await parseJsonResponse<MeResponse>(res);
    if (accessTokenRef.current !== token) return;
    setUserId(me.id);
    setPermissionLevel(
      Number.isFinite(me.permission_level) ? me.permission_level : 0
    );
  }, []);

  const login = useCallback(
    async (loginName: string, password: string) => {
      const epoch = ++authEpochRef.current;
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ login: loginName, password }),
      });
      const data = await parseJsonResponse<{ access_token: string }>(res);
      if (authEpochRef.current !== epoch) return;
      refreshInFlightRef.current = null;
      setUserId(null);
      setPermissionLevel(null);
      clearThreadWorkspaceMemory();
      setAccessTokenSynced(data.access_token);
      await loadPermissionLevel(data.access_token);
    },
    [loadPermissionLevel, setAccessTokenSynced]
  );

  const register = useCallback(
    async (username: string, email: string, password: string) => {
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ username, email, password }),
      });
      await parseJsonResponse<Record<string, unknown>>(res);
    },
    []
  );

  const logout = useCallback(async () => {
    authEpochRef.current += 1;
    refreshInFlightRef.current = null;
    setAccessTokenSynced(null);
    setPermissionLevel(null);
    await fetch(`${API_BASE}/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
  }, [setAccessTokenSynced]);

  const fetchJSON = useCallback(
    async <T,>(input: RequestInfo | URL, init: RequestInit = {}): Promise<T> => {
      const headers = new Headers(init.headers || {});
      const token = accessTokenRef.current;
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }

      const first = await fetch(input, { ...init, headers, credentials: "include" });
      if (first.status !== 401) {
        return parseJsonResponse<T>(first);
      }

      let retryToken: string | null = null;
      try {
        if (accessTokenRef.current !== token) throw new Error("Authentication changed");
        const newAccess = await refreshAccessSingleFlight();
        retryToken = newAccess;
        const retryHeaders = new Headers(init.headers || {});
        retryHeaders.set("Authorization", `Bearer ${newAccess}`);
        const second = await fetch(input, {
          ...init,
          headers: retryHeaders,
          credentials: "include",
        });
        return parseJsonResponse<T>(second);
      } catch (error) {
        if (accessTokenRef.current === (retryToken ?? token)) {
          setAccessTokenSynced(null);
          setPermissionLevel(null);
        }
        throw error;
      }
    },
    [refreshAccessSingleFlight, setAccessTokenSynced]
  );

  useEffect(() => {
    const maybeRefresh = async () => {
      const epoch = authEpochRef.current;
      try {
        if (getCookie("csrf_refresh")) {
          const token = await refreshAccess(API_BASE);
          if (authEpochRef.current !== epoch) return;
          setAccessTokenSynced(token);
          await loadPermissionLevel(token);
        }
      } catch {
        // Not authenticated on startup is an expected state.
      } finally {
        setAuthInitialized(true);
      }
    };
    maybeRefresh();
  }, [loadPermissionLevel, setAccessTokenSynced]);

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        userId,
        permissionLevel,
        isAuthenticated,
        authInitialized,
        login,
        register,
        logout,
        fetchJSON,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

