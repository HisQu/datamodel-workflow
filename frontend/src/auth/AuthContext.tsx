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

type AuthContextType = {
  accessToken: string | null;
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
  const isAuthenticated = !!accessToken;
  const [permissionLevel, setPermissionLevel] = useState<number | null>(null);

  const setAccessTokenSynced = useCallback((token: string | null) => {
    accessTokenRef.current = token;
    setAccessToken(token);
  }, []);

  const refreshAccessSingleFlight = useCallback(async (): Promise<string> => {
    if (!refreshInFlightRef.current) {
      refreshInFlightRef.current = (async () => {
        const token = await refreshAccess(API_BASE);
        setAccessTokenSynced(token);
        return token;
      })().finally(() => {
        refreshInFlightRef.current = null;
      });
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
    setPermissionLevel(
      Number.isFinite(me.permission_level) ? me.permission_level : 0
    );
  }, []);

  const login = useCallback(
    async (loginName: string, password: string) => {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ login: loginName, password }),
      });
      const data = await parseJsonResponse<{ access_token: string }>(res);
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
    await fetch(`${API_BASE}/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
    setAccessTokenSynced(null);
    setPermissionLevel(null);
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

      try {
        const newAccess = await refreshAccessSingleFlight();
        const retryHeaders = new Headers(init.headers || {});
        retryHeaders.set("Authorization", `Bearer ${newAccess}`);
        const second = await fetch(input, {
          ...init,
          headers: retryHeaders,
          credentials: "include",
        });
        return parseJsonResponse<T>(second);
      } catch (error) {
        setAccessTokenSynced(null);
        setPermissionLevel(null);
        throw error;
      }
    },
    [refreshAccessSingleFlight, setAccessTokenSynced]
  );

  useEffect(() => {
    const maybeRefresh = async () => {
      try {
        if (getCookie("csrf_refresh")) {
          const token = await refreshAccess(API_BASE);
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

