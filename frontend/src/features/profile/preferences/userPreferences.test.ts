import { beforeEach, expect, it, vi } from "vitest";
import { changeUserPreferences, DEFAULT_USER_PREFERENCES, readUserPreferences, type UserPreferences } from "../../../api/userPreferencesApi";
import { changePreferences, forgetPreferences, loadPreferences, preferencesSnapshot } from "./userPreferences";

vi.mock("../../../api/userPreferencesApi", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  readUserPreferences: vi.fn(),
  changeUserPreferences: vi.fn(),
}));

// Spec: the signed-in person's settings (accounts.md, each user's view settings) as the Run's message box uses them
// (Johannes, 30 Nov 10:20): a change shows at once and is sent at once for the account signed in; an answer for an
// account that is no longer signed in never lands on the next, and nothing is sent later under another session (Sol
// re-check P1); a first read the server answered before a saved change never undoes it (Sol re-check P2). Fictional
// accounts only.
const collapsed: UserPreferences = { ...DEFAULT_USER_PREFERENCES, composerCollapsed: true };
const settle = () => new Promise((resolve) => { setTimeout(resolve, 0); });
function deferred<T>() {
  let resolve: (value: T) => void = () => undefined;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

beforeEach(() => {
  vi.mocked(readUserPreferences).mockReset();
  vi.mocked(changeUserPreferences).mockReset();
  forgetPreferences();
});

it("never applies an answer to the next account, and sends nothing for the old one once its session ended", async () => {
  vi.mocked(readUserPreferences).mockResolvedValue(DEFAULT_USER_PREFERENCES);
  loadPreferences("fictional-ada");
  await settle();
  const answer = deferred<UserPreferences>();
  vi.mocked(changeUserPreferences).mockReturnValueOnce(answer.promise);
  const sent = changePreferences({ composerCollapsed: true });

  forgetPreferences();
  await changePreferences({ composerCollapsed: false });
  loadPreferences("fictional-bo");
  await settle();
  answer.resolve(collapsed);
  await sent;

  expect(vi.mocked(changeUserPreferences).mock.calls).toEqual([[{ composerCollapsed: true }]]);
  expect(preferencesSnapshot()).toMatchObject({ userId: "fictional-bo", status: "loaded", saving: false, preferences: DEFAULT_USER_PREFERENCES });
});

it("keeps a change saved while the first read was still on its way, over that read's older answer", async () => {
  const read = deferred<UserPreferences>();
  vi.mocked(readUserPreferences).mockReturnValueOnce(read.promise);
  loadPreferences("fictional-ada");
  vi.mocked(changeUserPreferences).mockResolvedValueOnce(collapsed);
  await changePreferences({ composerCollapsed: true });

  read.resolve(DEFAULT_USER_PREFERENCES);
  await settle();
  expect(preferencesSnapshot()).toMatchObject({ status: "loaded", preferences: { composerCollapsed: true } });
});

it("keeps a change still unanswered shown over an earlier change's answer", async () => {
  vi.mocked(readUserPreferences).mockResolvedValue(DEFAULT_USER_PREFERENCES);
  loadPreferences("fictional-ada");
  await settle();
  const first = deferred<UserPreferences>();
  const second = deferred<UserPreferences>();
  vi.mocked(changeUserPreferences).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
  const collapsing = changePreferences({ composerCollapsed: true });
  const opening = changePreferences({ openHelpInNewTab: false });

  first.resolve(collapsed);
  await collapsing;
  expect(preferencesSnapshot()).toMatchObject({ saving: true, preferences: { composerCollapsed: true, openHelpInNewTab: false } });
  second.resolve({ ...collapsed, openHelpInNewTab: false });
  await opening;
  expect(preferencesSnapshot()).toMatchObject({ saving: false, preferences: { composerCollapsed: true, openHelpInNewTab: false } });
});
