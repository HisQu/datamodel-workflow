import { useCallback, useEffect, useRef, useState } from "react";
import { readServerReadiness } from "../api/healthApi";
import { withinDeadline } from "../api/http/deadline";
import { isAbortError } from "../api/http/httpClient";
import { reportUiError, toUiError } from "../errors/uiError";
import { useRefreshWhileVisible } from "../shared/loading/useRefreshWhileVisible";
import { connectionAfterFailedReadinessCheck, type ServerConnection } from "./serverConnection";

/** How often the readiness check repeats while the app is open. */
const READINESS_CHECK_INTERVAL_MILLISECONDS = 30_000;
/** How long one check waits, before the next starts: a proxy may hold it 120 s (frontend/nginx.conf). */
const READINESS_CHECK_DEADLINE_MILLISECONDS = 20_000;

/** Check the server's readiness now, every 30 seconds while the tab is shown, and whenever the window regains focus. */
export function useServerConnection(): { connection: ServerConnection; checkNow: () => void } {
  const [connection, setConnection] = useState<ServerConnection>({ status: "checking" });
  const runningCheckRef = useRef<AbortController | null>(null);

  const checkNow = useCallback(() => {
    runningCheckRef.current?.abort();
    const controller = new AbortController();
    runningCheckRef.current = controller;
    // A check past its deadline fails as `serverTimedOut`; one the next check replaces is aborted.
    withinDeadline(READINESS_CHECK_DEADLINE_MILLISECONDS, controller.signal, readServerReadiness).then(
      () => {
        setConnection({ status: "connected" });
      },
      (caught: unknown) => {
        if (isAbortError(caught)) {
          return;
        }
        const error = toUiError(caught);
        reportUiError(error);
        setConnection(connectionAfterFailedReadinessCheck(error));
      },
    );
  }, []);

  useEffect(() => {
    checkNow();
    window.addEventListener("focus", checkNow);
    window.addEventListener("online", checkNow);
    return () => {
      window.removeEventListener("focus", checkNow);
      window.removeEventListener("online", checkNow);
      runningCheckRef.current?.abort();
    };
  }, [checkNow]);
  useRefreshWhileVisible(checkNow, READINESS_CHECK_INTERVAL_MILLISECONDS);

  return { connection, checkNow };
}
