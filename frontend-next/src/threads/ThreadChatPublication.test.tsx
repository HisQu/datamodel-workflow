import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { json, mockHttp, renderWithQueries } from "../sources/testFixtures";
import { events, nodes, recording, reviewStep, target, thread } from "./threadFixtures.testSupport";
import ThreadChat from "./ThreadChat";
import type { RecordedRun } from "./threadTypes";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../auth", async () => { const { account } = await import("./threadFixtures.testSupport"); return { useAuth: () => ({ account }) }; });
vi.mock("../i18n/useUiTranslation", () => ({ useUiTranslation: () => ({ t: (key: string) => key }) }));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

test("live thread mounts explicit publication and accepted-base comparison from its actual recording", async () => {
  const accepted: RecordedRun = { ...recording, checkpoints: [...recording.checkpoints, {
    ...recording.checkpoints[0], actor_mode: "person", actor_id: "owner", ordinal: 1, step_id: "accept-model",
    result: { reference: { kind: "accepted", producer_id: "accept-model", sha256: "receipt-hash" }, report: { valid: true },
      payload: { actor_id: "owner", operation_id: "actual-accept", target: target.reference } },
  }] };
  const requests = mockHttp(request => {
    const path = new URL(request.url).pathname;
    if (path === "/api/runs/thread") return json(thread);
    if (path.endsWith("/events")) return json(events);
    if (path.endsWith("/nodes")) return json(nodes);
    if (path.endsWith("/recording")) return json(accepted);
    if (path === "/api/steps") return json([reviewStep]);
    throw new Error(`Unexpected request ${request.url}`);
  });
  renderWithQueries(<ThreadChat threadId="thread" onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} onCandidateReady={vi.fn()} onReleased={vi.fn()} />);
  const selection = await screen.findByLabelText("Accepted model for publication");
  expect(screen.getByText("Compare with a current accepted model")).toBeInTheDocument();
  fireEvent.change(selection, { target: { value: JSON.stringify(target.reference) } });
  expect(await screen.findByText("threads.publicationTitle")).toBeInTheDocument();
  expect(requests.every(request => request.method === "GET")).toBe(true);
  expect(requests.some(request => request.url.includes("publication") || request.url.includes("extraction-releases"))).toBe(false);
});
