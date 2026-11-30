// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readServerReadiness } from "../api/healthApi";
import { useServerConnection } from "./useServerConnection";

vi.mock("../api/healthApi", () => ({ readServerReadiness: vi.fn() }));

let host: HTMLDivElement;
let root: Root;

function Probe() {
  return createElement("output", null, useServerConnection().connection.status);
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  host.remove();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

// Spec (live, 30 Nov): a proxy holds a request up to 120 s, longer than the 30 s between checks; a
// check whose answer does not come before the next one reads as no answer in time, not as "checking"
// for ever or the last verdict, and never as an unreachable one.
it("reads a readiness check that gets no answer before the next check as no answer in time", async () => {
  vi.mocked(readServerReadiness).mockImplementation((signal) => new Promise((_resolve, reject) => {
    signal?.addEventListener("abort", () => { reject(new DOMException("Aborted", "AbortError")); });
  }));
  await act(async () => { root.render(createElement(Probe)); await Promise.resolve(); });
  expect(host.textContent).toBe("checking");

  await act(async () => { await vi.advanceTimersByTimeAsync(30_000); });

  expect(host.textContent).toBe("timedOut");
});
