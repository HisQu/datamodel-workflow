import React, { createContext, useContext, useCallback, useEffect, useState } from "react";
import { getSocket, updateSocketAuth } from "../socket";

const API_BASE =
  window.location.hostname === "localhost" ? "http://localhost:8000" : "";

type AuthContextType = {
  accessToken: string | null;
  isAuthenticated: boolean;
  login: (login: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  fetchJSON: <T = any>(input: RequestInfo | URL, init?: RequestInit) => Promise<T>;
};

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function getCookie(name: string): string | null {
  const m = document.cookie.match(new RegExp("(^|; )" + name.replace(/([.$?*|{}()\[\]\\\/\+^])/g, "\\$1") + "=([^;]*)"));
  return m ? decodeURIComponent(m[2]) : null;
}

async function refreshAccess(API_BASE: string): Promise<string> {
  const csrf = getCookie("csrf_refresh");
  if (!csrf) throw new Error("No CSRF cookie");
  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "x-csrf-token": csrf },
    credentials: "include",
  });
  if (!res.ok) throw new Error(`Refresh failed: ${res.status}`); // 401 if refresh token expired
  const data = await res.json();
  return data.access_token as string;
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const isAuthenticated = !!accessToken;

  const login = useCallback(async (login: string, password: string) => {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ login, password }),
    });
    if (!res.ok) throw new Error("Login failed");
    const data = await res.json();
    setAccessToken(data.access_token);
  }, []);

  const register = useCallback(async (username: string, email: string, password: string) => {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ username, email, password }),
    });
    if (!res.ok) {
      const txt = await res.text();
      throw new Error(`Register failed: ${res.status} ${txt}`);
    }
  }, []);

  const logout = useCallback(async () => {
    await fetch(`${API_BASE}/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
    setAccessToken(null);
  }, []);

  const fetchJSON = useCallback(
    async <T,>(input: RequestInfo | URL, init: RequestInit = {}): Promise<T> => {
      const headers = new Headers(init.headers || {});
      if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
      // original api call, e.g. GET /api/regest/123
      const first = await fetch(input, { ...init, headers, credentials: "include" });

      // access token expired
      if (first.status === 401) {
        try {
          const newAccess = await refreshAccess(API_BASE);
          setAccessToken(newAccess);
          const retryHeaders = new Headers(init.headers || {});
          retryHeaders.set("Authorization", `Bearer ${newAccess}`);
          // retry original api call with new access token
          const second = await fetch(input, { ...init, headers: retryHeaders, credentials: "include" });
          if (!second.ok) throw new Error(`HTTP ${second.status}`);
          return (await second.json()) as T;
        } catch (e) {
          // refresh token expired / invalid
          setAccessToken(null);
          throw e;
        }
      }

      if (!first.ok) throw new Error(`HTTP ${first.status}`);
      return (await first.json()) as T;
    },
    [accessToken]
  );

  // Silent login on app load (if refresh token)
  useEffect(() => {
    const maybeRefresh = async () => {
      try {
        // if csrf cookie exists, try to refresh
        if (getCookie("csrf_refresh")) {
          const tok = await refreshAccess(API_BASE);
          setAccessToken(tok);
        }
      } catch {
        // still not authenticated → ok
      }
    };
    maybeRefresh();
  }, []);

  useEffect(() => {
  const s = getSocket(API_BASE, accessToken);
  if (accessToken) {
    updateSocketAuth(accessToken); // connect with new token
  } else if (s.connected) {
    s.disconnect();
  }

  // DEBUG
  s.on("connect", () => console.log("socket connected", s.id));
  s.on("disconnect", () => console.log("socket disconnected"));
  s.on("pong", (d) => console.log("pong", d));
  s.on("notice", (d) => console.log("notice", d));

  return () => {
    s.off("connect");
    s.off("disconnect");
    s.off("pong");
    s.off("notice");
  };
}, [accessToken]);

  return (
    <AuthContext.Provider value={{ accessToken, isAuthenticated, login, register, logout, fetchJSON }}>
      {children}
    </AuthContext.Provider>
  );
};


export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
