import { createContext, useContext } from "react";

/**
 * Where a chosen statement's action corrects it with the agent that made it, not "Ask a question" (Johannes, 25 Nov 15:16,
 * N-A): a result waiting for acceptance whose review offers a talk provides it, and `correct` opens that talk with a
 * request naming the statement. A question about a selection still goes to the chat.
 */
export interface StatementCorrection {
  /** `about`: the request's opening, naming the statement. */
  readonly correct: (about: string) => void;
}

export const StatementCorrectionContext = createContext<StatementCorrection | null>(null);

export function useStatementCorrection(): StatementCorrection | null {
  return useContext(StatementCorrectionContext);
}
