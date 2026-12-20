// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement, StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useLoad } from "./useLoad";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

// Spec: P-21 (Sol German names S1): requests carry the person's language, so a pane reads its data again when the
// language changes, keeping the current value in view until the new one arrives.
it("reads the data again when the person's language changes", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const load = vi.fn(() => Promise.resolve("fictional"));
  const shown: string[] = [];
  function Pane() {
    const { state } = useLoad(load);
    shown.push(state.status);
    return null;
  }
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(createElement(Pane));
    await Promise.resolve();
  });
  expect(load).toHaveBeenCalledTimes(1);
  await act(async () => {
    i18n.emit("languageChanged", "de");
    await Promise.resolve();
  });
  expect(load).toHaveBeenCalledTimes(2);
  expect(shown.at(-1)).toBe("loaded");
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
});

// Spec: a request that counts against a limit (a join link's lookup against its address's lock,
// #192.2) is sent once: the development build's replay of effects and a language change send no
// more, a failure stays until the person reloads, and leaving the pane aborts it.
describe("a request sent once", () => {
  function Pane({ load }: { load: (signal: AbortSignal) => Promise<string> }) {
    const { state, reload } = useLoad(load, { once: true });
    return createElement(
      "button",
      { type: "button", onClick: reload },
      state.status === "loaded" ? state.value : state.status,
    );
  }
  const ticks = async () => {
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  };

  it("is sent once under strict mode and over a language change, a failure too, until Try again", async () => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const signals: AbortSignal[] = [];
    const load = vi.fn((signal: AbortSignal) => {
      signals.push(signal);
      return Promise.reject(new Error("no answer"));
    });
    const container = document.createElement("div");
    const root = createRoot(container);
    await act(async () => {
      root.render(createElement(StrictMode, null, createElement(Pane, { load })));
      await ticks();
    });
    await act(async () => {
      i18n.emit("languageChanged", "de");
      await ticks();
    });

    expect(load).toHaveBeenCalledTimes(1);
    expect(signals[0]?.aborted).toBe(false);
    expect(container.textContent).toBe("failed");

    await act(async () => {
      container.querySelector("button")?.click();
      await ticks();
    });
    expect(load).toHaveBeenCalledTimes(2);
    await act(async () => {
      root.unmount();
      await ticks();
    });
    expect(signals.at(-1)?.aborted).toBe(true);
  });

  it("shows a new load's request once the old one has failed, and the new one's answer", async () => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const old = () => Promise.reject(new Error("no answer"));
    let answerFresh: (value: string) => void = () => undefined;
    const signals: AbortSignal[] = [];
    const fresh = (signal: AbortSignal) => {
      signals.push(signal);
      return new Promise<string>((resolve) => {
        answerFresh = resolve;
      });
    };
    const container = document.createElement("div");
    const root = createRoot(container);
    await act(async () => {
      root.render(createElement(Pane, { load: old }));
      await ticks();
    });
    expect(container.textContent).toBe("failed");

    await act(async () => {
      root.render(createElement(Pane, { load: fresh }));
      await ticks();
    });
    expect(container.textContent).toBe("loading");
    await act(async () => {
      answerFresh("fresh");
      await ticks();
    });

    expect(container.textContent).toBe("fresh");
    expect(signals).toHaveLength(1);
    expect(signals[0]?.aborted).toBe(false);
    await act(async () => {
      root.unmount();
      await ticks();
    });
  });
});
