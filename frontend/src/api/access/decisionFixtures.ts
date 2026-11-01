import type { PermittedAction } from "../permittedActions";
import type { AccessDecisions, AccessRefusal, AccessRemedy, Decision } from "./decisions";

/** Fictional decisions for tests, as module A serves them (SOT-02). */

export const ALLOWED: Decision<AccessRefusal> = { refusal: null, concern: null, remedy: null, projectId: null };

/** Refused for a permission one lacks, with what would open it if given. */
export function refused(remedy: AccessRemedy | null = null, projectId: string | null = null): Decision<AccessRefusal> {
  return { refusal: "missing_permission", concern: "viewer", remedy, projectId };
}

/** The decisions of a session or project overview allowing exactly `actions`. */
export function allowing(actions: readonly PermittedAction[], projectId: string | null = null): AccessDecisions {
  return new Map(actions.map((action) => [action, { ...ALLOWED, projectId }]));
}
