import { useCallback, useState } from "react";
import type { DecisionAction } from "../state/decisionRules";

/** A decision asked for outside the bar, with a count so asking for the same one again opens it again. */
export interface DecisionRequest {
  readonly action: DecisionAction;
  readonly count: number;
}

/** The review's openers of the decision bar's forms; the bar opens one only where it offers that action. */
export function useDecisionOpeners(): {
  readonly requested: DecisionRequest | null;
  readonly openDecision: (action: DecisionAction) => void;
} {
  const [requested, setRequested] = useState<DecisionRequest | null>(null);
  const openDecision = useCallback((action: DecisionAction) => {
    setRequested((last) => ({ action, count: (last?.count ?? 0) + 1 }));
  }, []);
  return { requested, openDecision };
}
