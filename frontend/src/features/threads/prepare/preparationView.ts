import type { ThreadIntent } from "./threadIntent";

/** What each kind's preparation view gets from the preparation page (WA-11). */
export interface PreparationViewProps<Intent extends ThreadIntent> {
  readonly intent: Intent;
  /** The idempotency key of this preparation's Start (`intentAddress.ts`). */
  readonly requestKey: string;
  /** Start made this Thread: the page opens it in place of the preparation. */
  /** `connectorId`: the PC the start chose to run on (F106), where the Thread goes live. */
  readonly onStarted: (threadId: string, connectorId?: string) => void;
}
