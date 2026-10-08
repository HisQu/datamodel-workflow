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
  account: UserProfile | null;
  accountLoadFailed: boolean;
  isAuthenticated: boolean;
  authInitialized: boolean;
  login: (login: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  fetchJSON: <T = any>(input: RequestInfo | URL, init?: RequestInit) => Promise<T>;
  fetchResponse: typeof fetch;
  savePortrait: (file: File) => Promise<void>;
  removePortrait: () => Promise<void>;
};

export type UserProfile = {
  id: string;
  username: string;
  email: string;
  email_verified: boolean;
  permission_level: number;
  portrait_data_url: string | null;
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
  const [account, setAccount] = useState<UserProfile | null>(null);
  const accountRef = useRef<UserProfile | null>(null);
  const [accountLoadFailed, setAccountLoadFailed] = useState(false);
  const userId = account?.id ?? null;
  const permissionLevel = account?.permission_level ?? null;

  const setAccountSynced = useCallback((value: UserProfile | null) => {
    accountRef.current = value;
    setAccount(value);
  }, []);

  const setAccessTokenSynced = useCallback((token: string | null) => {
    if (!token) {
      setAccountSynced(null);
      setAccountLoadFailed(false);
      clearThreadWorkspaceMemory();
    }
    accessTokenRef.current = token;
    setAccessToken(token);
  }, [setAccountSynced]);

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

  const loadAccount = useCallback(async (token: string) => {
    const epoch = authEpochRef.current;
    let requestToken = token;
    for (let attempt = 0; attempt < 2; attempt += 1) {
      try {
        const res = await fetch(`${API_BASE}/auth/me`, {
          method: "GET",
          headers: { Authorization: `Bearer ${requestToken}` },
          credentials: "include",
        });
        const me = await parseJsonResponse<UserProfile>(res);
        if (authEpochRef.current !== epoch || !accessTokenRef.current) return;
        setAccountSynced({ ...me, permission_level: Number.isFinite(me.permission_level)
          ? me.permission_level : 0, portrait_data_url: me.portrait_data_url ?? null });
        setAccountLoadFailed(false);
        return;
      } catch (error) {
        if (authEpochRef.current !== epoch || !accessTokenRef.current) return;
        if (attempt === 0 && accessTokenRef.current !== requestToken) {
          requestToken = accessTokenRef.current;
          continue;
        }
        setAccountLoadFailed(true);
        throw error;
      }
    }
  }, [setAccountSynced]);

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
      setAccountSynced(null);
      setAccountLoadFailed(false);
      clearThreadWorkspaceMemory();
      setAccessTokenSynced(data.access_token);
      await loadAccount(data.access_token);
    },
    [loadAccount, setAccessTokenSynced, setAccountSynced]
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
    await fetch(`${API_BASE}/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
  }, [setAccessTokenSynced]);

  const fetchResponse = useCallback<typeof fetch>(
    async (input, init = {}) => {
      const request = typeof Request !== "undefined" && input instanceof Request ? input : null;
      const retryInput = request?.clone() ?? input;
      const headers = new Headers(request?.headers);
      new Headers(init.headers).forEach((value, name) => headers.set(name, value));
      const token = accessTokenRef.current;
      const epoch = authEpochRef.current;
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }

      const first = await fetch(input, { ...init, headers, credentials: "include" });
      if (first.status !== 401) {
        return first;
      }

      if (authEpochRef.current !== epoch) throw new Error("Authentication changed");
      let retryToken = accessTokenRef.current;
      try {
        // Another request may already have refreshed this same login.
        if (retryToken === token) retryToken = await refreshAccessSingleFlight();
        if (!retryToken || authEpochRef.current !== epoch) throw new Error("Authentication changed");
      } catch (error) {
        if (authEpochRef.current === epoch && accessTokenRef.current === token) {
          setAccessTokenSynced(null);
        }
        throw error;
      }
      const retryHeaders = new Headers(headers);
      retryHeaders.set("Authorization", `Bearer ${retryToken}`);
      const second = await fetch(retryInput, { ...init, headers: retryHeaders, credentials: "include" });
      if (second.status === 401 && authEpochRef.current === epoch && accessTokenRef.current === retryToken)
        setAccessTokenSynced(null);
      return second;
    },
    [refreshAccessSingleFlight, setAccessTokenSynced]
  );

  const fetchJSON = useCallback(
    async <T,>(input: RequestInfo | URL, init?: RequestInit): Promise<T> =>
      parseJsonResponse<T>(await fetchResponse(input, init)),
    [fetchResponse]
  );

  const changePortrait = useCallback(async (file: File | null) => {
    const ownerId = accountRef.current?.id;
    if (!ownerId) throw new Error("Account unavailable");
    const epoch = authEpochRef.current;
    const form = new FormData();
    if (file) form.append("file", file);
    const updated = await fetchJSON<UserProfile>(`${API_BASE}/auth/me/portrait`, {
      method: file ? "PUT" : "DELETE",
      ...(file ? { body: form } : {}),
    });
    if (authEpochRef.current === epoch && accountRef.current?.id === ownerId &&
        updated.id === ownerId) {
      setAccountSynced({ ...updated, portrait_data_url: updated.portrait_data_url ?? null });
    }
  }, [fetchJSON, setAccountSynced]);
  const savePortrait = useCallback((file: File) => changePortrait(file), [changePortrait]);
  const removePortrait = useCallback(() => changePortrait(null), [changePortrait]);

  useEffect(() => {
    const maybeRefresh = async () => {
      const epoch = authEpochRef.current;
      try {
        if (getCookie("csrf_refresh")) {
          const token = await refreshAccess(API_BASE);
          if (authEpochRef.current !== epoch) return;
          setAccessTokenSynced(token);
          await loadAccount(token);
        }
      } catch {
        // Not authenticated on startup is an expected state.
      } finally {
        setAuthInitialized(true);
      }
    };
    maybeRefresh();
  }, [loadAccount, setAccessTokenSynced]);

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        userId,
        permissionLevel,
        account,
        accountLoadFailed,
        isAuthenticated,
        authInitialized,
        login,
        register,
        logout,
        fetchJSON,
        fetchResponse,
        savePortrait,
        removePortrait,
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

