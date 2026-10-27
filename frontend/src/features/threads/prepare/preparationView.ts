import type { ThreadIntent } from "./threadIntent";

/** What each kind's preparation view gets from the preparation page (WA-11). */
export interface PreparationViewProps<Intent extends ThreadIntent> {
  readonly intent: Intent;
  /** The idempotency key of this preparation's Start (`intentAddress.ts`). */
  readonly requestKey: string;
  /** Start made this Thread: the page opens it in place of the preparation. */
  readonly onStarted: (threadId: string) => void;
}
