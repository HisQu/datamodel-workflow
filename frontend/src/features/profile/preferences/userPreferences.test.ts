import { expect, it, vi } from "vitest";
import { changeUserPreferences, DEFAULT_USER_PREFERENCES, readUserPreferences, type UserPreferences } from "../../../api/userPreferencesApi";
import { changePreferences, loadPreferences } from "./userPreferences";

vi.mock("../../../api/userPreferencesApi", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  readUserPreferences: vi.fn(),
  changeUserPreferences: vi.fn(),
}));

// Spec: two quick changes of one setting (collapse, then open the Run's message box, Johannes 30 Nov 10:20) are kept as
// made: the later one reaches the server after the earlier one is answered, so the earlier can never overwrite it
// (Sol r1 P2-3). Fictional account.
it("sends a change only after the one before it is answered, in the order made", async () => {
  vi.mocked(readUserPreferences).mockResolvedValue(DEFAULT_USER_PREFERENCES);
  loadPreferences("fictional-user");
  let answerFirst: (saved: UserPreferences) => void = () => undefined;
  vi.mocked(changeUserPreferences)
    .mockImplementationOnce(() => new Promise((resolve) => { answerFirst = resolve; }))
    .mockResolvedValueOnce(DEFAULT_USER_PREFERENCES);

  const collapsed = changePreferences({ composerCollapsed: true });
  const opened = changePreferences({ composerCollapsed: false });
  await Promise.resolve();
  expect(vi.mocked(changeUserPreferences).mock.calls).toEqual([[{ composerCollapsed: true }]]);

  answerFirst({ ...DEFAULT_USER_PREFERENCES, composerCollapsed: true });
  await Promise.all([collapsed, opened]);
  expect(vi.mocked(changeUserPreferences).mock.calls).toEqual([[{ composerCollapsed: true }], [{ composerCollapsed: false }]]);
});
