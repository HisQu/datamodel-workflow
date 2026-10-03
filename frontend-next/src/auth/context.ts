import { createContext } from "react";
import type { components } from "../api/schema.generated";

export type AuthState = {
  account: components["schemas"]["UserOut"] | null;
  initialized: boolean;
  login: (login: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

export const AuthContext = createContext<AuthState | null>(null);
