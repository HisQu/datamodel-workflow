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
  /** Load again, but keep showing the current value until the new one arrives, also when this request fails. */
  readonly refresh: () => void;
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
}

/**
 * Run `load` when the pane mounts, whenever `load` changes, and on `reload`. Wrap `load` in
 * `useCallback` with the values it reads, so it changes exactly when they do. The previous
 * request is aborted, and its result ignored, when a new one starts or the pane unmounts.
 *
 * A `refresh` that fails is reported and leaves the value shown, as `PolledRead` does, so a form in the pane keeps what
 * was typed. Only the server's answer about the thing itself, such as a permission taken away, replaces the value.
 */
export function useLoad<T>(
  load: (signal: AbortSignal) => Promise<T>,
  { once = false }: LoadPolicy = {},
): LoadHandle<T> {
  const [request, setRequest] = useState<Request<T>>({ load, sequence: 0 });
  const [state, setState] = useState<LoadState<T>>({ status: "loading" });
  const sent = useRef<{
    readonly request: Request<T>;
    readonly answer: Promise<T>;
    readonly controller: AbortController;
  } | null>(null);
  const mounts = useRef(0);

  // A new `load` starts a new request; render-time state adjustment, not an effect.
  if (request.load !== load) {
    setRequest({ load, sequence: request.sequence + 1 });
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
          setState({ status: "loaded", value });
        }
      },
      (caught: unknown) => {
        if (!shown || controller.signal.aborted || isAbortError(caught)) {
          return;
        }
        const error = toUiError(caught);
        reportUiError(error);
        // Still loaded means a refresh: a first load, a reload and a new load set `loading` before they ask.
        setState((shown) =>
          shown.status === "loaded" && !isAnswerAboutTheThing(error) ? shown : { status: "failed", error },
        );
      },
    );
    return () => {
      shown = false;
      if (!once) controller.abort();
    };
  }, [request, once]);

  const reload = useCallback(() => {
    setRequest((current) => ({ load: current.load, sequence: current.sequence + 1 }));
    setState({ status: "loading" });
  }, []);

  const refresh = useCallback(() => {
    setRequest((current) => ({ load: current.load, sequence: current.sequence + 1 }));
  }, []);

  // Requests carry the person's language (`httpClient`): a new language reads the data again,
  // showing the current value until the new one arrives; a request sent once is not sent again.
  useEffect(() => {
    if (once) return undefined;
    i18n.on("languageChanged", refresh);
    return () => {
      i18n.off("languageChanged", refresh);
    };
  }, [refresh, once]);

  return { state, reload, refresh };
}
