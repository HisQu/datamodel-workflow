// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { parseProblemDetails } from "../../api/http/problemDetails";
import { UiErrorException, type UiError } from "../../errors/uiError";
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

// Spec: lost unsaved work is a defect, and a pane holds forms: reading again keeps what is shown when it fails, as
// `PolledRead`'s does; an answer that the person may not see the thing any more replaces it.
describe("a pane read again", () => {
  const problem = (status: number, code: string): UiError => {
    const read = parseProblemDetails({ status, code });
    if (read === null) throw new Error("no problem details");
    return { kind: "problem", problem: read };
  };
  const NO_ANSWER: UiError = { kind: "serverUnreachable" };

  let root: Root;
  afterEach(() => {
    act(() => {
      root.unmount();
    });
  });

  /** Shows a pane whose readings are answered in turn, an error as a failure; what it gives back asks and tells. */
  async function pane(...answers: readonly (string | UiError)[]) {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const left = [...answers];
    const load = async () => {
      const answer = left.shift() ?? NO_ANSWER;
      if (typeof answer === "string") return Promise.resolve(answer);
      throw new UiErrorException(answer);
    };
    let shown = "";
    let again: { readonly reload: () => void; readonly refresh: () => void } | null = null;
    function Pane() {
      const { state, reload, refresh } = useLoad(load);
      shown = state.status === "loaded" ? state.value : state.status;
      again = { reload, refresh };
      return null;
    }
    root = createRoot(document.createElement("div"));
    const settled = (ask: () => void) =>
      act(async () => {
        ask();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
    await settled(() => {
      root.render(createElement(Pane));
    });
    return {
      shown: () => shown,
      logged,
      ask: (how: "reload" | "refresh") => settled(() => again?.[how]()),
    };
  }

  it.each([
    ["no answer", NO_ANSWER],
    ["no answer in time", { kind: "serverTimedOut" } as const],
    ["a limit on how often to ask", problem(429, "rate_limited")],
  ])("keeps its value over %s, and takes the next answer", async (_name, failure) => {
    const { shown, ask } = await pane("typed over", failure, failure, "newer");
    await ask("refresh");
    expect(shown()).toBe("typed over");
    await ask("refresh");
    expect(shown()).toBe("typed over");
    await ask("refresh");
    expect(shown()).toBe("newer");
  });

  it("keeps its value over the server's own fault, and reports it", async () => {
    const { shown, ask, logged } = await pane("typed over", problem(500, "internal_error"));
    await ask("refresh");
    expect(shown()).toBe("typed over");
    expect(logged).toHaveBeenCalledWith(expect.stringContaining("internal_error"));
  });

  it.each([
    [401, "authentication_required"],
    [403, "permission_denied"],
    [404, "resource_not_found"],
  ])("lets its value go when the server answers %i", async (status, code) => {
    const { shown, ask } = await pane("not theirs any more", problem(status, code));
    await ask("refresh");
    expect(shown()).toBe("failed");
  });

  it("shows the failure of its first reading and of a reload", async () => {
    const { shown, ask } = await pane(NO_ANSWER, "shown", NO_ANSWER);
    expect(shown()).toBe("failed");
    await ask("reload");
    expect(shown()).toBe("shown");
    await ask("reload");
    expect(shown()).toBe("failed");
  });
});
