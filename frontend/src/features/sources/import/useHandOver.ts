import { useCallback, useEffect, useEffectEvent, useRef, useState } from "react";
import { useLoad } from "../../../shared/loading/useLoad";
import { readUpdateRun, type RunCheck } from "../connections/sourceConnectionsApi";

/**
 * Turns an import's receipt into its Run by itself, once (WA-12), and only on the first word on that Run: readable, it
 * opens; else the receipt stays, whatever a later focus, retry or grant shows. Without `onStarted` nothing opens.
 * Answers what the receipt says of the Run now: `waiting` until something is known, `null` where nobody asks.
 */
export function useHandOver({
  request,
  threadId,
  isStart,
  check,
  onStarted,
}: {
  /** What was asked for, the same for the receipt's whole wait: each request hands over at most once. */
  readonly request: string;
  /** The Run this request names; `null` while there is none. */
  readonly threadId: string | null;
  /** Whether that Run was just started: one that failed or has its proposal already is only linked. */
  readonly isStart: boolean;
  /** What a caller's read of the Run came to, or that the wait `ended` without one; else the Run is read here, once. */
  readonly check?: RunCheck | "ended" | undefined;
  readonly onStarted: ((threadId: string) => void) | undefined;
}): RunCheck | "ended" | "waiting" | null {
  const unread = onStarted !== undefined && check === undefined ? threadId : null;
  const load = useCallback(
    (signal: AbortSignal) => (unread === null ? Promise.resolve(null) : readUpdateRun(unread, signal)),
    [unread],
  );
  const { state } = useLoad(load, { once: true });
  // The read's answer counts only for the Run it asked about.
  const read = state.status === "loaded" && state.value?.threadId === unread ? state.value : null;
  const outcome = check ?? read?.check ?? null;
  const [first, setFirst] = useState<{ readonly request: string; readonly opens: boolean } | null>(null);
  if (outcome !== null && first?.request !== request) setFirst({ request, opens: isStart && outcome === "readable" });
  const opens = first?.request === request && first.opens ? threadId : null;
  const handedOver = useRef<string | null>(null);
  // The caller may pass a new handler with each render.
  const open = useEffectEvent((started: string) => onStarted?.(started));
  useEffect(() => {
    if (opens === null || handedOver.current === request) return;
    handedOver.current = request;
    open(opens);
  }, [opens, request]);
  return outcome ?? (onStarted === undefined ? null : "waiting");
}
