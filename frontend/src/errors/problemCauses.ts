import type { ProblemCauses } from "../api/generated/problemCodes";

/**
 * A problem's details as the type the server's error registry gives its code (M1): the server checks them against it
 * when a connector reports the problem, so the web app reads typed fields. Records stored before that check are not
 * guaranteed: a reader whose words depend on a vocabulary value checks it against `PROBLEM_CAUSE_VALUES`. `null` for
 * any other code.
 */
export function causeOf<C extends keyof ProblemCauses>(problem: { readonly code: string; readonly details: object }, code: C): ProblemCauses[C] | null {
  // The registry names the type; the server checked the details against it (above).
  return problem.code === code ? (problem.details as ProblemCauses[C]) : null;
}
