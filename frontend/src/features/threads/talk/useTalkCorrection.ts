import { useMemo, useState } from "react";
import type { StatementCorrection } from "../../chatReferences";

interface TalkCorrection {
  /** What a waiting result's view provides where its review offers the talk (N-A). */
  readonly correction: StatementCorrection;
  /** The talk's `key` and `opening`: each correction opens it anew, begun with its statement. */
  readonly talkKey: number;
  readonly opening: string | undefined;
}

/**
 * A chosen statement's correction through the review's talk (Johannes, 25 Nov 15:16, N-A): the one state both review
 * views keep, a change set's or a result's review (`WaitingStepView`) and an input review's form (`HumanStepEntries`).
 */
export default function useTalkCorrection(): TalkCorrection {
  const [correcting, setCorrecting] = useState<{ readonly opening: string; readonly count: number } | null>(null);
  const correction = useMemo<StatementCorrection>(() => ({
    correct: (opening) => { setCorrecting((last) => ({ opening, count: (last?.count ?? 0) + 1 })); },
  }), []);
  return { correction, talkKey: correcting?.count ?? 0, opening: correcting?.opening };
}
