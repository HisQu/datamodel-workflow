// @vitest-environment happy-dom
import i18n from "i18next";
import { act, createElement, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { parseProblemDetails } from "../../api/http/problemDetails";
import { UiErrorException, type UiError } from "../../errors/uiError";
import { useLoad, type LoadHandle } from "./useLoad";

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

// Spec: lost unsaved work is a defect, and a pane holds forms: what nobody asked for, a clock's poll or the reading for
// a new language, keeps what is shown when it fails, as `PolledRead`'s does. A caller's `refresh` may follow the
// person's own save, whose result the old value would hide, so its failure shows; and what a person may no longer
// see never stays.
describe("a pane read again", () => {
  const problem = (status: number, code: string): UiError => {
    const read = parseProblemDetails({ status, code });
    if (read === null) throw new Error("no problem details");
    return { kind: "problem", problem: read };
  };
  const NO_ANSWER: UiError = { kind: "serverUnreachable" };
  const NEVER = new Promise<string>(() => undefined);

  const BY_NOBODY = ["poll", "new language"] as const;
  type ByNobody = (typeof BY_NOBODY)[number];

  let root: Root;
  afterEach(() => {
    act(() => {
      root.unmount();
    });
  });

  /** Shows a pane whose readings are answered in turn, an error as a failure; what it gives back asks and tells. */
  async function pane(...answers: readonly (string | UiError | Promise<string>)[]) {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const left = [...answers];
    const load = async () => {
      const answer = left.shift() ?? NO_ANSWER;
      if (typeof answer === "string" || answer instanceof Promise) return answer;
      throw new UiErrorException(answer);
    };
    let shown = "";
    let handle: Omit<LoadHandle<string>, "state"> | null = null;
    function Pane() {
      const { state, ...asks } = useLoad(load);
      shown = state.status === "loaded" ? state.value : state.status;
      handle = asks;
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
      ask: (how: "reload" | "refresh" | ByNobody) =>
        settled(() => {
          if (how === "new language") i18n.emit("languageChanged", "de");
          else handle?.[how]();
        }),
    };
  }

  const overBoth = <T>(cases: readonly T[]) => BY_NOBODY.flatMap((how) => cases.map((found) => [how, found] as const));

  // A fault of DMW's own is reported in the console; what a person can act on is not (`reportUiError`).
  const FAILURES = [
    { failure: NO_ANSWER, reported: 0 },
    { failure: problem(429, "rate_limited"), reported: 0 },
    { failure: problem(500, "internal_error"), reported: 1 },
  ];
  it.each(overBoth(FAILURES))(
    "keeps its value over a failed %s, and takes the next answer",
    async (how, { failure, reported }) => {
      const { shown, ask, logged } = await pane("shown", failure, "newer");
      await ask(how);
      expect(shown()).toBe("shown");
      expect(logged).toHaveBeenCalledTimes(reported);
      await ask(how);
      expect(shown()).toBe("newer");
    },
  );

  it.each(
    overBoth([
      problem(403, "permission_denied"),
      problem(404, "resource_not_found"),
      { kind: "unexpectedResponse", status: 401, reason: "notProblemDetails" } as const,
      { kind: "unexpectedResponse", status: 403, reason: "invalidJson" } as const,
    ]),
  )("lets its value go when a %s says the person may not see it any more", async (how, refusal) => {
    const { shown, ask } = await pane("not theirs", refusal);
    await ask(how);
    expect(shown()).toBe("failed");
  });

  it("shows the failure of its first reading, of a reload and of a refresh a caller asks for", async () => {
    const { shown, ask } = await pane(NO_ANSWER, "shown", NO_ANSWER, "again", NO_ANSWER);
    expect(shown()).toBe("failed");
    for (const [how, then] of [
      ["reload", "shown"],
      ["refresh", "failed"],
      ["refresh", "again"],
      ["reload", "failed"],
    ] as const) {
      await ask(how);
      expect(shown()).toBe(then);
    }
  });

  it.each(BY_NOBODY)("shows the failure of a %s only where it overtook one a caller asked for", async (how) => {
    const { shown, ask } = await pane("before", NEVER, NEVER, NO_ANSWER, "after", NO_ANSWER);
    await ask("refresh");
    await ask(how);
    expect(shown()).toBe("before");
    await ask(how);
    expect(shown()).toBe("failed");
    await ask("refresh");
    await ask(how);
    expect(shown()).toBe("after");
  });
});
