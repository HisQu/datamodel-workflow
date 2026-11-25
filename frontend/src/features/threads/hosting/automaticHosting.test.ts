// @vitest-environment happy-dom
import { afterEach, expect, it, vi } from "vitest";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { acceptHostOffer, attachConnector, readAutomaticHost } from "../../../api/threads/threadHostingApi";
import { readThread } from "../../../api/threads/threadsApi";
import { changeThreadSettings } from "../data/settingsChanges";
import { applyHostingChoice, runOnOwnConnector, takeOver, takeOverAutomatically } from "./automaticHosting";

vi.mock("../../../api/threads/threadHostingApi", () => ({ readAutomaticHost: vi.fn(), attachConnector: vi.fn(), acceptHostOffer: vi.fn() }));
vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
vi.mock("../data/settingsChanges", () => ({ changeThreadSettings: vi.fn() }));
afterEach(() => { vi.clearAllMocks(); });

const route = { kind: "agent", agent_id: "fictional-agent", model_id: null } as const;
const settings = { route, permission_profile: "reviewed" } as unknown as ThreadSettings;
const saved = { threadId: "thread-1", state: "saved", lastEntryNumber: 4, bindings: {}, settings: { route: null } } as unknown as ThreadOverview;

// Spec: F55 with BA12-02: the server alone decides where your own Thread runs; the browser keeps no choice of its own.
it("runs your saved Thread where the server says, with the settings it chose", async () => {
  vi.mocked(readThread).mockResolvedValue(saved);
  vi.mocked(readAutomaticHost).mockResolvedValue({ connectorId: "office-pc", route, settings });

  await expect(runOnOwnConnector("thread-1")).resolves.toBe(true);

  // One step (Sol R3 S6): the settings go with the attach, never written before it.
  expect(changeThreadSettings).not.toHaveBeenCalled();
  expect(attachConnector).toHaveBeenCalledExactlyOnceWith("thread-1", "office-pc", { settings, lastEntryNumber: 4 });
  expect(window.localStorage.length).toBe(0);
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
  const live = { threadId: "thread-1", state: "live", attachedConnector: "laptop", lastEntryNumber: 7, bindings: {}, settings: { ...settings, fallback_routes: [], reply_tools: { dmw: [] } } } as unknown as ThreadOverview;
  const desk = { kind: "agent", agent_id: "codex", model_id: "fictional-luna" } as const;

  await applyHostingChoice(live, { connectorId: "desk-pc", route: desk, permissionProfile: "reviewed", fallbackRoutes: [], dropsDefaultReplyTools: false });

  expect(changeThreadSettings).not.toHaveBeenCalled();
  expect(attachConnector).toHaveBeenCalledExactlyOnceWith("thread-1", "desk-pc", { settings: expect.objectContaining({ route: desk }) as unknown, lastEntryNumber: 7 });
});

// Spec: T-9 with the Sol audit at 18dcf7e58, item 1: taking over sends the taker's route and profile with the acceptance, so
// nothing waiting runs with the previous host's; no second write can fail after the hand-off.
it("takes over with the chosen route and profile in the acceptance itself", async () => {
  const theirs = { threadId: "thread-1", state: "live", lastEntryNumber: 9, bindings: {}, settings: { ...settings, fallback_routes: [], reply_tools: { dmw: [] } } } as unknown as ThreadOverview;
  const desk = { kind: "agent", agent_id: "codex", model_id: "fictional-luna" } as const;

  await takeOver("offer-1", theirs, { connectorId: "desk-pc", route: desk, permissionProfile: "mine", fallbackRoutes: [], dropsDefaultReplyTools: false }, 9);
  vi.mocked(readAutomaticHost).mockResolvedValue({ connectorId: "office-pc", route, settings });
  await expect(takeOverAutomatically("offer-2", theirs, 9)).resolves.toBe(true);

  expect(changeThreadSettings).not.toHaveBeenCalled();
  expect(acceptHostOffer).toHaveBeenNthCalledWith(1, "offer-1", "desk-pc", 9, expect.objectContaining({ route: desk, permission_profile: "mine" }));
  expect(acceptHostOffer).toHaveBeenNthCalledWith(2, "offer-2", "office-pc", 9, settings);
});
