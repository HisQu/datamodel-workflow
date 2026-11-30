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

/**
 * What the store knows of the signed-in account beyond its snapshot: the settings as the server last answered them, the
 * changes sent since and not yet answered (oldest first), and whether a change was saved after the account's settings
 * were first read. A new account gets a new one, so an answer for another account never lands on it.
 */
interface AccountWrites {
  readonly userId: string;
  confirmed: UserPreferences;
  unanswered: readonly UserPreferencesChange[];
  savedSinceRead: boolean;
}

let account: AccountWrites | null = null;

/** Reads the account's settings once; a new account starts again from the defaults. */
export function loadPreferences(userId: string): void {
  if (snapshot.userId === userId && snapshot.status !== "idle" && snapshot.status !== "failed") {
    return;
  }
  const reading: AccountWrites = { userId, confirmed: DEFAULT_USER_PREFERENCES, unanswered: [], savedSinceRead: false };
  account = reading;
  update({ ...INITIAL, userId, status: "loading" });
  readUserPreferences().then(
    (preferences) => {
      if (account !== reading) return;
      // A change saved meanwhile answered with the whole settings, newer than this read (Sol re-check P2).
      if (!reading.savedSinceRead) reading.confirmed = preferences;
      update({ ...snapshot, status: "loaded", preferences: shownOf(reading), error: null });
    },
    (caught: unknown) => {
      if (account === reading) {
        update({ ...snapshot, status: "failed", error: toUiError(caught) });
      }
    },
  );
}

/**
 * Shows the change at once and sends it at once, for the account signed in now; nothing is held back to be sent later,
 * when someone else may be signed in. The server's answer replaces the settings, or a refusal undoes the change; changes
 * still unanswered stay shown over either. Nothing is sent while nobody's settings are loaded.
 */
export async function changePreferences(change: UserPreferencesChange): Promise<void> {
  const writes = account;
  if (writes === null || snapshot.userId !== writes.userId) return;
  writes.unanswered = [...writes.unanswered, change];
  update({ ...snapshot, preferences: changed(snapshot.preferences, change), saving: true });
  let error: UiError | null = null;
  try {
    writes.confirmed = await changeUserPreferences(change);
    writes.savedSinceRead = true;
  } catch (caught) {
    error = toUiError(caught);
  }
  writes.unanswered = writes.unanswered.filter((other) => other !== change);
  if (account !== writes) return;
  update({ ...snapshot, ...(error === null ? { status: "loaded" as const } : {}), preferences: shownOf(writes), saving: writes.unanswered.length > 0, error });
}

/** The settings as shown: the server's last answer with the changes still unanswered on top. */
function shownOf(writes: AccountWrites): UserPreferences {
  return writes.unanswered.reduce(changed, writes.confirmed);
}

/** The session ended: its account's settings and the answers still due for it are forgotten, never applied to the next. */
export function forgetPreferences(): void {
  if (account === null && snapshot.userId === null) return;
  account = null;
  update(INITIAL);
}

/** The store's current snapshot, for code outside React and for tests. */
export function preferencesSnapshot(): PreferencesSnapshot {
  return snapshot;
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
  const ended = session.status === "signedOut" || session.status === "expired";
  useEffect(() => {
    if (userId !== null) {
      loadPreferences(userId);
    } else if (ended) {
      forgetPreferences();
    }
  }, [userId, ended]);
  const current = useSyncExternalStore(subscribe, () => snapshot, () => INITIAL);
  // Another account's settings never show, even for the moment before the new read starts.
  return current.userId === userId ? current : { ...INITIAL, userId };
}
