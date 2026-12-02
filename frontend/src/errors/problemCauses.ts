import type { ProblemCauses } from "../api/generated/problemCodes";

/**
 * A problem's details as the type the server's error registry gives its code (M1): the server checks them against it
 * when a connector reports the problem, so the web app reads typed fields and parses nothing itself. `null` for any
 * other code.
 */
export function causeOf<C extends keyof ProblemCauses>(problem: { readonly code: string; readonly details: object }, code: C): ProblemCauses[C] | null {
  return problem.code === code ? problem.details : null;
}
