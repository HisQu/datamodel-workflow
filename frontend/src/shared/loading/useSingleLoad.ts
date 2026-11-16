import { useCallback, useEffect, useRef, useState } from "react";
import { isAbortError } from "../../api/http/httpClient";
import { reportUiError, toUiError } from "../../errors/uiError";
import type { LoadState } from "./useLoad";

export interface SingleLoadHandle<T> {
  readonly state: LoadState<T>;
  /** Ask again, as the person's own Try again. */
  readonly retry: () => void;
}

/**
 * Run `load` once for this pane and keep its answer: for a request that must not repeat by
 * itself, such as a join link's lookup, which counts against its address's lock (#192.2).
 * Unlike `useLoad`, a language change does not ask again, a failure is kept until `retry` (a
 * request that got no answer may still have counted), and the development build's replay of
 * effects asks only once. Leaving the pane aborts a request still running, so a request that
 * waits to be tried again sends nothing more.
 */
export function useSingleLoad<T>(load: (signal: AbortSignal) => Promise<T>): SingleLoadHandle<T> {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<LoadState<T>>({ status: "loading" });
  const held = useRef<{ readonly load: typeof load; readonly attempt: number; readonly answer: Promise<T>; readonly controller: AbortController } | null>(null);
  const mounts = useRef(0);

  // Abort only when the pane is really left: the development build unmounts and mounts again at once.
  useEffect(() => {
    mounts.current += 1;
    return () => {
      mounts.current -= 1;
      queueMicrotask(() => {
        if (mounts.current === 0) held.current?.controller.abort();
      });
    };
  }, []);

  useEffect(() => {
    if (held.current?.load !== load || held.current.attempt !== attempt) {
      held.current?.controller.abort();
      const controller = new AbortController();
      held.current = { load, attempt, answer: load(controller.signal), controller };
    }
    const { answer, controller } = held.current;
    let shown = true;
    answer.then(
      (value) => {
        if (shown) setState({ status: "loaded", value });
      },
      (caught: unknown) => {
        if (!shown || controller.signal.aborted || isAbortError(caught)) return;
        const error = toUiError(caught);
        reportUiError(error);
        setState({ status: "failed", error });
      },
    );
    return () => {
      shown = false;
    };
  }, [load, attempt]);

  const retry = useCallback(() => {
    setState({ status: "loading" });
    setAttempt((current) => current + 1);
  }, []);

  return { state, retry };
}
