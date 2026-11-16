// @vitest-environment happy-dom
import { act, createElement, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import { useSingleLoad } from "./useSingleLoad";

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

function Pane({ load }: { load: (signal: AbortSignal) => Promise<string> }) {
  const { state } = useSingleLoad(load);
  return createElement("p", null, state.status === "loaded" ? state.value : state.status);
}

// Spec: a request that counts against the address's lock (a join link's lookup, #192.2) is sent
// once per pane: the development build's replay of effects and a language change ask no more,
// and the request is not aborted by the replay.
it("asks once in the development build's strict mode and keeps its answer over a language change", async () => {
  const signals: AbortSignal[] = [];
  const load = vi.fn((signal: AbortSignal) => { signals.push(signal); return Promise.resolve("the answer"); });
  await act(async () => {
    root.render(createElement(StrictMode, null, createElement(Pane, { load })));
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });
  await act(async () => {
    await i18n.changeLanguage("de");
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });

  expect(container.textContent).toBe("the answer");
  expect(load).toHaveBeenCalledTimes(1);
  expect(signals[0]?.aborted).toBe(false);
});

it("aborts its request when the pane is left", async () => {
  const signals: AbortSignal[] = [];
  const load = (signal: AbortSignal) => { signals.push(signal); return new Promise<string>(() => undefined); };
  await act(async () => {
    root.render(createElement(StrictMode, null, createElement(Pane, { load })));
    await Promise.resolve();
  });
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  root = createRoot(container);

  expect(signals).toHaveLength(1);
  expect(signals[0]?.aborted).toBe(true);
});
