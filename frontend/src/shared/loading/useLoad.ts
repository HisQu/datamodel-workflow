import i18n from "i18next";
import { useCallback, useEffect, useRef, useState } from "react";
import { isAbortError } from "../../api/http/httpClient";
import { isAnswerAboutTheThing, reportUiError, toUiError, type UiError } from "../../errors/uiError";

/** The state of one pane's data. Each pane loads, shows and fails on its own. */
export type LoadState<T> =
  | { readonly status: "loading" }
  | { readonly status: "loaded"; readonly value: T }
  | { readonly status: "failed"; readonly error: UiError };

export interface LoadHandle<T> {
  readonly state: LoadState<T>;
  readonly reload: () => void;
  /**
   * Load again, but keep showing the current value until the answer. A failure replaces it: the caller's own save may
   * stand behind this, and the old value would hide it.
   */
  readonly refresh: () => void;
  /**
   * Load again, asked for by nobody: what a clock does to keep the pane current (`useRefreshWhileVisible`). A failure
   * keeps the value shown, and what a person is typing in the pane, and is reported.
   */
  readonly poll: () => void;
}

export interface LoadPolicy {
  /**
   * Send each request once and never by itself again: for a request that counts against a
   * limit, such as a join link's lookup against its address's lock (#192.2). A language change
   * does not read again, a failure stays until `reload` (a request that got no answer may still
   * have counted), and the development build's replay of effects shares the one request. Leaving
   * the pane still aborts it.
   */
  readonly once?: boolean;
}

interface Request<T> {
  readonly load: (signal: AbortSignal) => Promise<T>;
  readonly sequence: number;
  /** Whether a caller asked for it (`refresh`), so its failure must show; nobody asks for a poll or a new language. */
  readonly asked: boolean;
}

/**
 * Run `load` when the pane mounts, whenever `load` changes, and on `reload`. Wrap `load` in
 * `useCallback` with the values it reads, so it changes exactly when they do. The previous
 * request is aborted, and its result ignored, when a new one starts or the pane unmounts.
 *
 * What nobody asked for, a poll or the reading for a new language, leaves the value shown when it fails and reports
 * that, as `PolledRead` does, so a form in the pane keeps what was typed. An answer about the thing itself, such as a
 * permission taken away, replaces the value all the same.
 */
export function useLoad<T>(
  load: (signal: AbortSignal) => Promise<T>,
  { once = false }: LoadPolicy = {},
): LoadHandle<T> {
  const [request, setRequest] = useState<Request<T>>({ load, sequence: 0, asked: false });
  const [state, setState] = useState<LoadState<T>>({ status: "loading" });
  const sent = useRef<{
    readonly request: Request<T>;
    readonly answer: Promise<T>;
    readonly controller: AbortController;
  } | null>(null);
  /** The request answered last: one a caller asked for is owed an answer until then. */
  const answered = useRef<Request<T> | null>(null);
  const mounts = useRef(0);

  // A new `load` starts a new request; render-time state adjustment, not an effect.
  if (request.load !== load) {
    setRequest({ load, sequence: request.sequence + 1, asked: false });
    setState({ status: "loading" });
  }

  // Once: abort when the pane is really left, not at the development build's replay, which mounts again at once.
  useEffect(() => {
    mounts.current += 1;
    return () => {
      mounts.current -= 1;
      queueMicrotask(() => {
        if (mounts.current === 0) sent.current?.controller.abort();
      });
    };
  }, []);

  useEffect(() => {
    if (!once || sent.current?.request !== request) {
      sent.current?.controller.abort();
      const controller = new AbortController();
      sent.current = { request, answer: request.load(controller.signal), controller };
    }
    const { answer, controller } = sent.current;
    let shown = true;
    answer.then(
      (value) => {
        if (shown && !controller.signal.aborted) {
          answered.current = request;
          setState({ status: "loaded", value });
        }
      },
      (caught: unknown) => {
        if (!shown || controller.signal.aborted || isAbortError(caught)) {
          return;
        }
        const error = toUiError(caught);
        reportUiError(error);
        answered.current = request;
        // Still loaded means it was read again: a first load, a reload and a new load set `loading` before they ask.
        const kept = !request.asked && !isAnswerAboutTheThing(error);
        setState((current) => (kept && current.status === "loaded" ? current : { status: "failed", error }));
      },
    );
    return () => {
      shown = false;
      if (!once) controller.abort();
    };
  }, [request, once]);

  const reload = useCallback(() => {
    setRequest((current) => ({ load: current.load, sequence: current.sequence + 1, asked: true }));
    setState({ status: "loading" });
  }, []);

  const refresh = useCallback(() => {
    setRequest((current) => ({ load: current.load, sequence: current.sequence + 1, asked: true }));
  }, []);

  // Overtaking a request a caller asked for, it answers for that one too.
  const poll = useCallback(() => {
    setRequest((current) => ({
      load: current.load,
      sequence: current.sequence + 1,
      asked: current.asked && answered.current !== current,
    }));
  }, []);

  // Requests carry the person's language (`httpClient`): a new language reads the data again,
  // showing the current value until the new one arrives; a request sent once is not sent again.
  useEffect(() => {
    if (once) return undefined;
    i18n.on("languageChanged", poll);
    return () => {
      i18n.off("languageChanged", poll);
    };
  }, [poll, once]);

  return { state, reload, refresh, poll };
}
