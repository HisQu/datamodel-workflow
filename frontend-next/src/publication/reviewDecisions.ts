import type { RdfTerm } from "./types";

export interface AskDecision { answer: "" | "true" | "false"; revision: string }

export interface SelectDecision {
  mode: "unset" | "empty" | "rows";
  revision: string;
  variables: string[];
  rows: Array<Record<string, RdfTerm>>;
}

export function validSelectDecision(decision: SelectDecision, expectedVariables: string[] = [],
  requireReview = true): boolean {
  if ((requireReview && !decision.revision.trim()) || decision.mode === "unset") return false;
  if (decision.mode === "empty") return true;
  if (new Set(decision.variables).size !== decision.variables.length) return false;
  if (expectedVariables.length && (decision.variables.length !== expectedVariables.length ||
    !decision.variables.every(variable => expectedVariables.includes(variable)))) return false;
  return decision.variables.length > 0 && decision.rows.length > 0 &&
    decision.variables.every(variable => /^[A-Za-z_][A-Za-z0-9_]*$/.test(variable)) &&
    decision.rows.every(row => decision.variables.every(variable => {
      const term = row[variable];
      return Boolean(term?.value.trim()) && Boolean(term?.kind) && !(term.datatype && term.language);
    }));
}

export function reviewId(): string {
  return `review_${crypto.randomUUID().replace(/-/g, "")}`;
}

