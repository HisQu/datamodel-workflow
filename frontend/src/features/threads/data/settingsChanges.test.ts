import { beforeEach, expect, it, vi } from "vitest";
import type { ThreadBindings, ThreadSettings } from "../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { changeSettings, readThread } from "../../../api/threads/threadsApi";
import { UiErrorException } from "../../../errors/uiError";
import { changeThreadSettings, changeToSettings, settingsChange, type SettingsBase } from "./settingsChanges";

/**
 * Several controls write a Run's settings, and module C replaces them whole, conditional on the
 * last entry the writer saw (T-1). A change is one field's: when the log moved on, it lands on
 * what the Run has now, so a change made meanwhile by another tab or control stays; a second
 * conflict is the caller's to show (review R2-03). Fictional Runs only.
 */

vi.mock("../../../api/threads/threadsApi", () => ({ changeSettings: vi.fn(), readThread: vi.fn() }));

const modelA = { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } as const;
const modelB = { kind: "agent", agent_id: "fictional-agent", model_id: "model-b" } as const;

/** Module C's log as far as settings go: a change is taken only on the newest entry, and replaces settings and bindings whole. */
const log = {
  lastEntryNumber: 4,
  settings: {} as ThreadSettings,
  bindings: {} as ThreadBindings,
  alwaysMovedOn: false,
};

function conflict(): UiErrorException {
  const details = { last_entry_number: log.lastEntryNumber + (log.alwaysMovedOn ? 1 : 0) };
  return new UiErrorException({
    kind: "problem",
    problem: {
      type: "urn:dmw:error:thread_log_conflict",
      title: "",
      status: 409,
      detail: "",
      instance: "",
      code: "thread_log_conflict",
      requestId: "",
      details,
    },
  });
}

const snapshot = (): SettingsBase => ({
  threadId: "thread-1",
  lastEntryNumber: log.lastEntryNumber,
  settings: log.settings,
  bindings: log.bindings,
});

beforeEach(() => {
  Object.assign(log, {
    lastEntryNumber: 4,
    settings: {
      route: modelA,
      step_routes: {},
      permission_profile: "reviewed",
      fallback_routes: [],
      reply_tools: { dmw: [], skill_servers: [], agent_skills: [] },
      stop_before_agent_steps: false,
    } as unknown as ThreadSettings,
    bindings: { subject: null } as unknown as ThreadBindings,
    alwaysMovedOn: false,
  });
  vi.mocked(changeSettings)
    .mockReset()
    .mockImplementation((_threadId, expected, settings, bindings) => {
      if (log.alwaysMovedOn || expected !== log.lastEntryNumber) return Promise.reject(conflict());
      Object.assign(log, { lastEntryNumber: log.lastEntryNumber + 1, settings, bindings });
      return Promise.resolve({} as never);
    });
  vi.mocked(readThread)
    .mockReset()
    .mockImplementation(() => Promise.resolve(snapshot() as ThreadOverview));
});

it("keeps both of two changes to different fields made from the same read: the later lands on the earlier", async () => {
  // Two tabs read the Run at entry 4; one turns "Stop before agent steps" on, the other gives a step its own LLM.
  const read = snapshot();
  await changeThreadSettings(
    read,
    settingsChange((settings) => ({ ...settings, stop_before_agent_steps: true })),
  );
  await changeThreadSettings(
    read,
    settingsChange((settings) => ({ ...settings, step_routes: { annotate: modelB } })),
  );

  expect(log.settings).toMatchObject({
    stop_before_agent_steps: true,
    step_routes: { annotate: modelB },
    route: modelA,
  });
  expect(log.lastEntryNumber).toBe(6);
});

it("keeps another tab's bindings when the settings change lands after them", async () => {
  const read = snapshot();
  await changeThreadSettings(read, ({ settings, bindings }) => ({
    settings,
    bindings: { ...bindings, subject: "letter-7@v1" },
  }));
  await changeThreadSettings(
    read,
    settingsChange((settings) => ({ ...settings, route: modelB })),
  );

  expect(log.bindings).toMatchObject({ subject: "letter-7@v1" });
  expect(log.settings).toMatchObject({ route: modelB });
});

it("refuses plainly when the log moved on again after the Run was read anew, and changes nothing", async () => {
  log.alwaysMovedOn = true;
  const before = log.settings;

  await expect(
    changeThreadSettings(
      snapshot(),
      settingsChange((settings) => ({ ...settings, route: modelB })),
    ),
  ).rejects.toMatchObject({ uiError: { kind: "problem", problem: { code: "thread_log_conflict" } } });
  expect(changeSettings).toHaveBeenCalledTimes(2);
  expect(log.settings).toBe(before);
});

it("sends nothing where the Run already has what the change means", async () => {
  log.settings = { ...log.settings, stop_before_agent_steps: true };
  await changeThreadSettings(
    snapshot(),
    settingsChange((settings) =>
      settings.stop_before_agent_steps === true ? null : { ...settings, stop_before_agent_steps: true },
    ),
  );

  expect(changeSettings).not.toHaveBeenCalled();
});

it("applies a whole setup chosen elsewhere (the server's automatic host) only in the fields it changed", async () => {
  const read = snapshot();
  const chosen = { ...read.settings, route: modelB, permission_profile: "reviewed-b" };
  await changeThreadSettings(
    read,
    settingsChange((settings) => ({ ...settings, stop_before_agent_steps: true })),
  );
  await changeThreadSettings(read, changeToSettings(read.settings, chosen));

  expect(log.settings).toMatchObject({
    route: modelB,
    permission_profile: "reviewed-b",
    stop_before_agent_steps: true,
  });
  // Spec: Sol on 44488c0f0, item 6: a choice is made on the settings it saw. A profile it suggests for a profile that was gone
  // doesn't replace the profile another tab saved meanwhile; its own fallback edit still lands.
  // keeps a field another write changed since the choice was made and applies the choice's other fields.
  {
    const seen: ThreadSettings = { ...snapshot().settings, permission_profile: "gone", fallback_routes: [] };
    const chosen: ThreadSettings = { ...seen, permission_profile: "suggested", fallback_routes: [modelB] };
    const savedMeanwhile: ThreadSettings = { ...seen, permission_profile: "saved-in-tab-b" };

    const applied = changeToSettings(seen, chosen)({ settings: savedMeanwhile, bindings: snapshot().bindings });

    expect(applied?.settings).toMatchObject({ permission_profile: "saved-in-tab-b", fallback_routes: [modelB] });
  }
});

// Spec: Sol r1 S4: a change decided on something the Run no longer has (a step going back to a default that changed
// meanwhile) isn't applied anew: the conflict is shown.
it("shows the conflict where the Run read anew no longer has what the change was decided on", async () => {
  const read = snapshot();
  await changeThreadSettings(
    read,
    settingsChange((settings) => ({ ...settings, route: modelB })),
  );
  const cleared = settingsChange((settings) => ({ ...settings, step_routes: {} }));

  await expect(
    changeThreadSettings(read, cleared, (current) => current.settings.route === modelA),
  ).rejects.toMatchObject({ uiError: { problem: { code: "thread_log_conflict" } } });
  expect(log.lastEntryNumber).toBe(5);
});
