// @vitest-environment happy-dom
import { afterEach, expect, it, vi } from "vitest";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { attachConnector, readAutomaticHost } from "../../../api/threads/threadHostingApi";
import { readThread } from "../../../api/threads/threadsApi";
import { changeThreadSettings } from "../data/settingsChanges";
import { runOnOwnConnector } from "./automaticHosting";

vi.mock("../../../api/threads/threadHostingApi", () => ({ readAutomaticHost: vi.fn(), attachConnector: vi.fn() }));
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

  expect(changeThreadSettings).toHaveBeenCalledWith("thread-1", 4, settings, saved.bindings);
  expect(attachConnector).toHaveBeenCalledWith("thread-1", "office-pc");
  expect(window.localStorage.length).toBe(0);
});

it("leaves the Thread saved, changing nothing, when the server leaves the choice to you", async () => {
  vi.mocked(readThread).mockResolvedValue(saved);
  vi.mocked(readAutomaticHost).mockResolvedValue(null);

  await expect(runOnOwnConnector("thread-1")).resolves.toBe(false);

  expect(changeThreadSettings).not.toHaveBeenCalled();
  expect(attachConnector).not.toHaveBeenCalled();
});
