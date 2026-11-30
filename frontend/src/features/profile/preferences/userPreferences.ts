import { useEffect, useSyncExternalStore } from "react";
import { isAbortError } from "../../../api/http/httpClient";
import { onSessionChange, reportEndedSession } from "../../../api/http/sessionCredentials";
import {
  changeUserPreferences,
  DEFAULT_USER_PREFERENCES,
  readUserPreferences,
  sameStarredLlm,
  type AccountPreferences,
  type UserPreferences,
  type UserPreferencesChange,
} from "../../../api/userPreferencesApi";
import { toUiError, type UiError } from "../../../errors/uiError";
import { useSession } from "../../../session/sessionContext";

/**
 * The signed-in user's view settings for the whole app (accounts.md, As built: each user's
 * view settings), read once per session and shared by every view that uses them: the
 * Workflow graph's toolbar and Profile change the same value. A change shows at once and
 * goes back if the server refuses it.
 *
 * `idle` → `loading` → `loaded` | `failed`; while changes wait for the server, `saving` is
 * set. Until loaded, views use the defaults.
 *
 * The settings belong to one session of one account. A new session (sign-in, sign-out, the
 * session's end) forgets them. Reads and changes go to the server one at a time, in the order
 * made, so each answer is the newest state and opposite changes are kept in their order. An
 * answer that names another account than this tab's (another tab signed in and replaced the
 * browser's session cookie) is refused, and this tab's session has ended.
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

interface StoreState {
  readonly userId: string | null;
  readonly status: PreferencesStatus;
  /** As the server last answered. */
  readonly confirmed: UserPreferences;
  /** Changes not yet answered, oldest first: shown at once, sent one at a time. */
  readonly pending: readonly UserPreferencesChange[];
  readonly error: UiError | null;
}

const INITIAL_STATE: StoreState = { userId: null, status: "idle", confirmed: DEFAULT_USER_PREFERENCES, pending: [], error: null };
const INITIAL: PreferencesSnapshot = snapshotOf(INITIAL_STATE);

/** The requests of one session for one account, in the order made. A new line leaves the old one's answers unread. */
interface RequestLine {
  tail: Promise<void>;
}

let state: StoreState = INITIAL_STATE;
let snapshot: PreferencesSnapshot = INITIAL;
let line: RequestLine = { tail: Promise.resolve() };
const listeners = new Set<() => void>();

function snapshotOf(from: StoreState): PreferencesSnapshot {
  return {
    userId: from.userId,
    status: from.status,
    preferences: from.pending.reduce(changed, from.confirmed),
    saving: from.pending.length > 0,
    error: from.error,
  };
}

function update(next: StoreState): void {
  state = next;
  snapshot = snapshotOf(next);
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

/** Starts again for `userId`, or for no one: what the last line still sends is never read. */
function startOver(userId: string | null): RequestLine {
  line = { tail: Promise.resolve() };
  update({ ...INITIAL_STATE, userId });
  return line;
}

onSessionChange(() => {
  startOver(null);
});

/** Sends `request` after every earlier one of `of`; `apply` runs only while `of` is still the line. */
function inLine(of: RequestLine, request: () => Promise<AccountPreferences>, apply: (outcome: LineOutcome) => void): Promise<void> {
  const run = of.tail.then(async () => {
    if (line !== of) return;
    const userId = state.userId;
    let outcome: Outcome;
    try {
      const answer = await request();
      outcome = answer.userId === userId ? { kind: "answered", preferences: answer.preferences } : { kind: "otherAccount" };
    } catch (caught) {
      outcome = isAbortError(caught) ? { kind: "abandoned" } : { kind: "failed", error: toUiError(caught) };
    }
    if (line !== of) return;
    if (outcome.kind === "otherAccount") {
      // The browser's cookie is another account's now: this tab's session is over (P1).
      startOver(null);
      reportEndedSession();
      return;
    }
    apply(outcome);
  });
  of.tail = run;
  return run;
}

type Outcome =
  | { readonly kind: "answered"; readonly preferences: UserPreferences }
  | { readonly kind: "failed"; readonly error: UiError }
  | { readonly kind: "otherAccount" }
  /** Its session ended before the answer was read. */
  | { readonly kind: "abandoned" };

/** What a request's own step is left to apply. */
type LineOutcome = Exclude<Outcome, { kind: "otherAccount" }>;

/** Reads the account's settings once per session; another account starts again from the defaults. */
export function loadPreferences(userId: string): void {
  if (state.userId === userId && (state.status === "loading" || state.status === "loaded")) {
    return;
  }
  const of = state.userId === userId ? line : startOver(userId);
  update({ ...state, status: "loading" });
  void inLine(of, () => readUserPreferences(), (outcome) => {
    if (outcome.kind === "answered") update({ ...state, status: "loaded", confirmed: outcome.preferences, error: null });
    if (outcome.kind === "failed") update({ ...state, status: "failed", error: outcome.error });
  });
}

/**
 * Shows the change at once and sends it after every earlier one; the server's answer becomes
 * the settings, or a refusal takes back this change alone. Before an account's settings were
 * asked for, there is nothing to change.
 */
export function changePreferences(change: UserPreferencesChange): Promise<void> {
  if (state.userId === null) return Promise.resolve();
  update({ ...state, pending: [...state.pending, change] });
  return inLine(line, () => changeUserPreferences(change), (outcome) => {
    const pending = state.pending.slice(1);
    if (outcome.kind === "answered") update({ ...state, status: "loaded", confirmed: outcome.preferences, pending, error: null });
    else update({ ...state, pending, error: outcome.kind === "failed" ? outcome.error : state.error });
  });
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
