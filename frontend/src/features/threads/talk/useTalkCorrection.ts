import { useMemo, useState } from "react";
import type { StatementCorrection } from "../../chatReferences";
import { useThreadContext } from "../page/threadPageContext";

interface TalkCorrection {
  /** What a waiting result's view provides where its review offers the talk (N-A). */
  readonly correction: StatementCorrection;
  /** The talk's `key`: the review and the correction it was opened for, so each opens it anew and a newer review never
   * shows an older one's draft or sends with its submission (Sol review, 25 Nov, P2). */
  readonly talkKey: string;
  readonly opening: string | undefined;
}

/**
 * A chosen statement's correction through the review's talk (Johannes, 25 Nov 15:16, N-A): the one state both review
 * views keep, a change set's or a result's review (`WaitingStepView`) and an input review's form (`HumanStepEntries`),
 * for the review whose request entry is `reviewEntry`.
 */
export default function useTalkCorrection(reviewEntry: number): TalkCorrection {
  // The Run's message box comes back with it, as Daniel asked (#255); the cursor stays in the talk.
  const { showComposer } = useThreadContext();
  const [correcting, setCorrecting] = useState<{
    readonly review: number;
    readonly opening: string;
    readonly count: number;
  } | null>(null);
  const correction = useMemo<StatementCorrection>(
    () => ({
      correct: (opening) => {
        setCorrecting((last) => ({ review: reviewEntry, opening, count: (last?.count ?? 0) + 1 }));
        showComposer("correction");
      },
    }),
    [reviewEntry, showComposer],
  );
  const current = correcting?.review === reviewEntry ? correcting : null;
  return { correction, talkKey: `${reviewEntry}:${current?.count ?? 0}`, opening: current?.opening };
}
