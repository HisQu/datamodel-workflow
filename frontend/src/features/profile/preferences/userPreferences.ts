import { useEffect, useSyncExternalStore } from "react";
import {
  changeUserPreferences,
  DEFAULT_USER_PREFERENCES,
  readUserPreferences,
  sameStarredLlm,
  type UserPreferences,
  type UserPreferencesChange,
} from "../../../api/userPreferencesApi";
import { toUiError, type UiError } from "../../../errors/uiError";
import { useSession } from "../../../session/sessionContext";

/**
 * The signed-in user's view settings for the whole app (accounts.md, As built: each user's
 * view settings), read once per account and shared by every view that uses them: the
 * Workflow graph's toolbar and Profile change the same value. A change shows at once and
 * goes back if the server refuses it.
 *
 * `idle` → `loading` → `loaded` | `failed`; a change keeps the status and sets `saving`
 * until the server answers. Until loaded, views use the defaults.
 */

export type PreferencesStatus = "idle" | "loading" | "loaded" | "failed";

export interface PreferencesSnapshot {
  /** The account they belong to; `null` before anyone signed in. */
  readonly userId: string | null;
  readonly status: PreferencesStatus;
  readonly preferences: UserPreferences;
  readonly saving: boolean;
  /** The last read or change that failed; cleared by the next success. */
  readonly error: UiError | null;
}

const INITIAL: PreferencesSnapshot = { userId: null, status: "idle", preferences: DEFAULT_USER_PREFERENCES, saving: false, error: null };

let snapshot: PreferencesSnapshot = INITIAL;
const listeners = new Set<() => void>();

function update(next: PreferencesSnapshot): void {
  snapshot = next;
  for (const listener of listeners) {
    listener();
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Reads the account's settings once; a new account starts again from the defaults. */
export function loadPreferences(userId: string): void {
  if (snapshot.userId === userId && snapshot.status !== "idle" && snapshot.status !== "failed") {
    return;
  }
  update({ ...INITIAL, userId, status: "loading" });
  confirmed = DEFAULT_USER_PREFERENCES;
  unanswered = [];
  readUserPreferences().then(
    (preferences) => {
      if (snapshot.userId === userId) {
        confirmed = preferences;
        update({ ...snapshot, status: "loaded", preferences: unanswered.reduce(changed, preferences), error: null });
      }
    },
    (caught: unknown) => {
      if (snapshot.userId === userId) {
        update({ ...snapshot, status: "failed", error: toUiError(caught) });
      }
    },
  );
}

/** The settings as the server last kept them, and the changes sent after, oldest first, each until it is answered. */
let confirmed: UserPreferences = DEFAULT_USER_PREFERENCES;
let unanswered: readonly UserPreferencesChange[] = [];
/** Changes reach the server one after another, in the order made, so a later one is never overwritten by an earlier. */
let sending: Promise<void> = Promise.resolve();

/**
 * Shows the change at once; the server's answer replaces it, or a refusal undoes it. Changes made meanwhile stay shown
 * over either, as they are sent after it.
 */
export function changePreferences(change: UserPreferencesChange): Promise<void> {
  const { userId } = snapshot;
  unanswered = [...unanswered, change];
  update({ ...snapshot, preferences: changed(snapshot.preferences, change), saving: true });
  const sent = sending.then(() => send(userId, change));
  sending = sent;
  return sent;
}

async function send(userId: string | null, change: UserPreferencesChange): Promise<void> {
  let error: UiError | null = null;
  try {
    const saved = await changeUserPreferences(change);
    if (snapshot.userId === userId) confirmed = saved;
  } catch (caught) {
    error = toUiError(caught);
  }
  if (snapshot.userId !== userId) return;
  unanswered = unanswered.filter((other) => other !== change);
  const preferences = unanswered.reduce(changed, confirmed);
  update({ ...snapshot, ...(error === null ? { status: "loaded" as const } : {}), preferences, saving: unanswered.length > 0, error });
}

/** The settings as they read once `change` is kept: a star is added to or taken from the others, one agent's level set or cleared. */
function changed(preferences: UserPreferences, change: UserPreferencesChange): UserPreferences {
  const { favouriteWorkflow, starredLlm, reasoningLevel, ...settings } = change;
  const favouriteWorkflows = new Set(preferences.favouriteWorkflows);
  if (favouriteWorkflow?.favourite === true) favouriteWorkflows.add(favouriteWorkflow.workflow);
  if (favouriteWorkflow?.favourite === false) favouriteWorkflows.delete(favouriteWorkflow.workflow);
  const others = starredLlm === undefined ? preferences.starredLlms : preferences.starredLlms.filter((star) => !sameStarredLlm(star, starredLlm.llm));
  const starredLlms = starredLlm?.starred === true ? [...others, starredLlm.llm] : others;
  const otherLevels = Object.entries(preferences.reasoningLevels).filter(([agentId]) => agentId !== reasoningLevel?.agentId);
  const reasoningLevels = reasoningLevel?.effortId == null ? Object.fromEntries(otherLevels) : { ...Object.fromEntries(otherLevels), [reasoningLevel.agentId]: reasoningLevel.effortId };
  return { ...preferences, ...settings, favouriteWorkflows, starredLlms, reasoningLevels };
}

/** The signed-in user's settings, read when first needed. */
export function useUserPreferences(): PreferencesSnapshot {
  const { session } = useSession();
  const userId = session.status === "signedIn" ? session.session.account.userId : null;
  useEffect(() => {
    if (userId !== null) {
      loadPreferences(userId);
    }
  }, [userId]);
  const current = useSyncExternalStore(subscribe, () => snapshot, () => INITIAL);
  // Another account's settings never show, even for the moment before the new read starts.
  return current.userId === userId ? current : { ...INITIAL, userId };
}
