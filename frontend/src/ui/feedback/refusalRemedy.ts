import { createContext, type ReactNode } from "react";
import type { Decision } from "../../api/access/decisions";

/**
 * The ways on from a refusal for a permission one lacks (accounts.md GS-8): BlockedState lays out
 * what is missing and who can add it, and shows these after them. The working app supplies
 * Access's own (the project's Access page and Ask, `app/WorkingAppRemedies.tsx`); without them, as
 * at sign-in, a refusal says its words only. So reusable UI carries no request flow (B1).
 */
export const RefusalRemedyContext = createContext<((decision: Decision) => ReactNode) | null>(null);
