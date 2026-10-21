import type { Grant, GrantAction, GrantTerms } from "./serverKeysApi";

/** The terms an administrator types: empty fields mean "no limit" or "every route". */
export function termsOf(form: { calls: string; tokens: string; expires: string; chosen: readonly string[] | null }): GrantTerms {
  const count = (text: string) => (text.trim() === "" ? null : Number.parseInt(text, 10));
  return {
    routes: form.chosen,
    budgetCalls: count(form.calls),
    budgetTokens: count(form.tokens),
    expiresAt: form.expires === "" ? null : new Date(`${form.expires}T23:59:59Z`).toISOString(),
  };
}

/** The actions a grant's state allows (its state machine on the server). */
export function grantActions(grant: Pick<Grant, "state">): readonly GrantAction[] {
  switch (grant.state) {
    case "active":
      return ["suspend", "revoke"];
    case "suspended":
      return ["resume", "revoke"];
    case "revoked":
      return [];
  }
}
