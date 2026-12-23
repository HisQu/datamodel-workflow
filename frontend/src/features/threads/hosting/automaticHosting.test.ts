// @vitest-environment happy-dom
import { afterEach, expect, it, vi } from "vitest";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { acceptHostOffer, attachConnector, readAutomaticHost } from "../../../api/threads/threadHostingApi";
import { readThread } from "../../../api/threads/threadsApi";
import { changeThreadSettings } from "../data/settingsChanges";
import { applyHostingChoice, runOnOwnConnector, takeOver, takeOverAutomatically } from "./automaticHosting";

vi.mock("../../../api/threads/threadHostingApi", () => ({
  readAutomaticHost: vi.fn(),
  attachConnector: vi.fn(),
  acceptHostOffer: vi.fn(),
}));
vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
vi.mock("../data/settingsChanges", async (original) => ({
  ...(await original<object>()),
  changeThreadSettings: vi.fn(),
}));
afterEach(() => {
  vi.clearAllMocks();
});

const route = { kind: "agent", agent_id: "fictional-agent", model_id: null } as const;
const settings = { route, permission_profile: "reviewed" } as unknown as ThreadSettings;
const saved = {
  threadId: "thread-1",
  state: "saved",
  lastEntryNumber: 4,
  bindings: {},
  settings: { route: null },
} as unknown as ThreadOverview;

// Spec: F55 with BA12-02: the server alone decides where your own Thread runs; the browser keeps no choice of its own.
it("runs your saved Thread where the server says, with the settings it chose", async () => {
  vi.mocked(readThread).mockResolvedValue(saved);
  vi.mocked(readAutomaticHost).mockResolvedValue({ connectorId: "office-pc", route, settings, lastEntryNumber: null });

  await expect(runOnOwnConnector("thread-1")).resolves.toBe(true);

  // One step (Sol R3 S6): the settings go with the attach, never written before it.
  expect(changeThreadSettings).not.toHaveBeenCalled();
  expect(attachConnector).toHaveBeenCalledExactlyOnceWith("thread-1", "office-pc", { settings, lastEntryNumber: 4 });
  expect(window.localStorage.length).toBe(0);
});

// Spec: Sol on 44488c0f0, item 8: the server's choice and the entry it was made at are one snapshot; a settings write another
// tab made after it is refused by the attach, never overwritten with the older choice.
it("goes live conditional on the entry the server chose its settings at", async () => {
  vi.mocked(readThread).mockResolvedValue({ ...saved, lastEntryNumber: 8 });
  vi.mocked(readAutomaticHost).mockResolvedValue({ connectorId: "office-pc", route, settings, lastEntryNumber: 7 });

  await runOnOwnConnector("thread-1");

  expect(attachConnector).toHaveBeenCalledExactlyOnceWith("thread-1", "office-pc", { settings, lastEntryNumber: 7 });
});

it("leaves the Thread saved, changing nothing, when the server leaves the choice to you", async () => {
  vi.mocked(readThread).mockResolvedValue(saved);
  vi.mocked(readAutomaticHost).mockResolvedValue(null);

  await expect(runOnOwnConnector("thread-1")).resolves.toBe(false);

  expect(changeThreadSettings).not.toHaveBeenCalled();
  expect(attachConnector).not.toHaveBeenCalled();
});

// Spec: TR-B1b-02 with Sol S2: moving a live Thread to another PC sends the host's choice with the move, as one step; nothing is written before it.
it("moves a live Thread with the host's choice in one step", async () => {
  const live = {
    threadId: "thread-1",
    state: "live",
    attachedConnector: "laptop",
    lastEntryNumber: 7,
    bindings: {},
    settings: { ...settings, fallback_routes: [], reply_tools: { dmw: [] } },
  } as unknown as ThreadOverview;
  const desk = { kind: "agent", agent_id: "codex", model_id: "fictional-luna" } as const;

  await applyHostingChoice(live, {
    connectorId: "desk-pc",
    route: desk,
    permissionProfile: "reviewed",
    fallbackRoutes: [],
    dropsDefaultReplyTools: false,
  });

  expect(changeThreadSettings).not.toHaveBeenCalled();
  expect(attachConnector).toHaveBeenCalledExactlyOnceWith("thread-1", "desk-pc", {
    settings: expect.objectContaining({ route: desk }) as unknown,
    lastEntryNumber: 7,
  });
});

// Spec: Sol r1 S2 on review R2-03: the hosting form carries the Run's LLM along; on the same PC its save changes only the
// fields the host changed there, so an LLM another tab saved meanwhile stays.
it("changes only the hosting fields the host changed when the Run stays on its PC", async () => {
  const live = {
    threadId: "thread-1",
    state: "live",
    attachedConnector: "laptop",
    lastEntryNumber: 7,
    bindings: {},
    settings: { ...settings, fallback_routes: [], reply_tools: { dmw: [] } },
  } as unknown as ThreadOverview;
  const otherTabs = { kind: "agent", agent_id: "fictional-agent", model_id: "fictional-llm-b" } as const;

  await applyHostingChoice(live, {
    connectorId: "laptop",
    route,
    permissionProfile: "reviewed-b",
    fallbackRoutes: [],
    dropsDefaultReplyTools: false,
  });

  const change = vi.mocked(changeThreadSettings).mock.calls[0]?.[1];
  const now = { settings: { ...live.settings, route: otherTabs }, bindings: live.bindings };
  expect(change?.(now)?.settings).toEqual({ ...live.settings, route: otherTabs, permission_profile: "reviewed-b" });
});

// Spec: Sol r2 S2: the form keeps what it was opened on; a fallback another tab added since stays when the host changes
// only the profile.
it("keeps a fallback another tab added after the hosting form opened", async () => {
  const openedOn = { ...settings, fallback_routes: [], reply_tools: { dmw: [] } } as unknown as ThreadSettings;
  const fallback = { kind: "agent", agent_id: "fictional-agent", model_id: "fictional-llm-c" } as const;
  const live = {
    threadId: "thread-1",
    state: "live",
    attachedConnector: "laptop",
    lastEntryNumber: 8,
    bindings: {},
    settings: { ...openedOn, fallback_routes: [fallback] },
  } as unknown as ThreadOverview;

  await applyHostingChoice(
    live,
    {
      connectorId: "laptop",
      route,
      permissionProfile: "reviewed-b",
      fallbackRoutes: [],
      dropsDefaultReplyTools: false,
    },
    openedOn,
  );

  const change = vi.mocked(changeThreadSettings).mock.calls[0]?.[1];
  expect(change?.({ settings: live.settings, bindings: live.bindings })?.settings).toEqual({
    ...live.settings,
    permission_profile: "reviewed-b",
  });
});

// Spec: T-9 with the Sol audit at 18dcf7e58, item 1: taking over sends the taker's route and profile with the acceptance, so
// nothing waiting runs with the previous host's; no second write can fail after the hand-off.
it("takes over with the chosen route and profile in the acceptance itself", async () => {
  const theirs = {
    threadId: "thread-1",
    state: "live",
    lastEntryNumber: 9,
    bindings: {},
    settings: { ...settings, fallback_routes: [], reply_tools: { dmw: [] } },
  } as unknown as ThreadOverview;
  const desk = { kind: "agent", agent_id: "codex", model_id: "fictional-luna" } as const;

  await takeOver("offer-1", theirs, {
    connectorId: "desk-pc",
    route: desk,
    permissionProfile: "mine",
    fallbackRoutes: [],
    dropsDefaultReplyTools: false,
  });
  vi.mocked(readAutomaticHost).mockResolvedValue({ connectorId: "office-pc", route, settings, lastEntryNumber: null });
  await expect(takeOverAutomatically("offer-2", theirs, 9)).resolves.toBe(true);

  expect(changeThreadSettings).not.toHaveBeenCalled();
  expect(acceptHostOffer).toHaveBeenNthCalledWith(
    1,
    "offer-1",
    "desk-pc",
    9,
    expect.objectContaining({ route: desk, permission_profile: "mine" }),
  );
  expect(acceptHostOffer).toHaveBeenNthCalledWith(2, "offer-2", "office-pc", 9, settings);
});

// Spec: Sol r1 on e4e54e4ba, R2 and R6: a server choice made on another entry than the taker confirmed is no choice, and
// going live with no settings change is still conditional on the entry the server chose at.
it("takes no automatic choice made on another entry and attaches conditionally without a settings change", async () => {
  const theirs = {
    threadId: "thread-1",
    state: "live",
    lastEntryNumber: 9,
    bindings: {},
    settings,
  } as unknown as ThreadOverview;
  vi.mocked(readAutomaticHost).mockResolvedValue({ connectorId: "office-pc", route, settings, lastEntryNumber: 10 });
  await expect(takeOverAutomatically("offer-3", theirs, 9)).resolves.toBe(false);
  expect(acceptHostOffer).not.toHaveBeenCalled();

  vi.mocked(readThread).mockResolvedValue(saved);
  vi.mocked(readAutomaticHost).mockResolvedValue({
    connectorId: "office-pc",
    route,
    settings: null,
    lastEntryNumber: 4,
  });
  await runOnOwnConnector("thread-1");
  expect(attachConnector).toHaveBeenCalledExactlyOnceWith("thread-1", "office-pc", {
    settings: null,
    lastEntryNumber: 4,
  });
});
