import { useEffect, useState, useSyncExternalStore, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { bindAuthFetch } from "../api/transport";
import { AuthContext } from "./context";
import { AuthSession } from "./session";

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [session] = useState(() => new AuthSession(() => queryClient.clear()));
  const snapshot = useSyncExternalStore(session.subscribe, session.getSnapshot);

  useEffect(() => {
    const unbind = bindAuthFetch(session.fetch);
    void session.initialize();
    return unbind;
  }, [session]);

  return (
    <AuthContext.Provider
      value={{ ...snapshot, login: session.login, register: session.register, logout: session.logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}
