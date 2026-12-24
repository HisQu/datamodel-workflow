import type { ExpectedResult } from "../../../api/content/questionContent";

/** Exactly the solutions a query must give (content.md D-10): each row a term per variable, or `null` for none. */
export type ExactResult = Extract<ExpectedResult, { kind: "solutions" }>;

/** What "exactly these results" starts from: one variable still to name, and no row. */
export const NEW_EXACT_RESULT: ExactResult = { kind: "solutions", variables: [""], rows: [] };

const without = <T>(values: readonly T[], index: number): T[] => values.filter((_, at) => at !== index);
const replaced = <T>(values: readonly T[], index: number, value: T): T[] =>
  values.map((old, at) => (at === index ? value : old));

export function withVariable(result: ExactResult, index: number, name: string): ExactResult {
  return { ...result, variables: replaced(result.variables, index, name) };
}

/** A new variable has no value in the rows there are. */
export function withNewVariable({ variables, rows, ...kind }: ExactResult): ExactResult {
  return { ...kind, variables: [...variables, ""], rows: rows.map((row) => [...row, null]) };
}

/** The variable goes with its value in each row. */
export function withoutVariable({ variables, rows, ...kind }: ExactResult, index: number): ExactResult {
  return { ...kind, variables: without(variables, index), rows: rows.map((row) => without(row, index)) };
}

export function withNewRow(result: ExactResult): ExactResult {
  return { ...result, rows: [...result.rows, result.variables.map(() => null)] };
}

export function withoutRow(result: ExactResult, index: number): ExactResult {
  return { ...result, rows: without(result.rows, index) };
}

/** A cell as typed; a blank one has no value. */
export function withCell(result: ExactResult, rowIndex: number, column: number, typed: string): ExactResult {
  const cell = typed.trim() === "" ? null : typed;
  return { ...result, rows: result.rows.map((row, at) => (at === rowIndex ? replaced(row, column, cell) : row)) };
}
