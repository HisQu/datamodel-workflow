import { useEffect, useState, type ReactNode } from "react";
import { apiWebSocketUrl } from "../../../api/http/apiConfiguration";
import { reportRefusedRequest } from "../../../api/http/refusedRequests";
import { reportEndedSession } from "../../../api/http/sessionCredentials";
import { readEntries } from "../../../api/threads/threadsApi";
import { servedBuildIsNewer } from "../../../serverStatus/appBuild";
import { ThreadLiveContext } from "./threadLiveContext";
import { ThreadLiveClient } from "./threadLiveClient";

/** One live client for the signed-in app; it connects only while a Thread is watched. */
export default function ThreadLiveProvider({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new ThreadLiveClient({
        socketUrl: () => apiWebSocketUrl("/threads/live", window.location.href),
        readEntries: (threadId, after, limit) => readEntries(threadId, after, limit),
        onSessionEnded: reportEndedSession,
        onRefused: reportRefusedRequest,
        // The server came back after a drop, as after a deploy: look for a newer build of the app at once (F164).
        onReopened: () => {
          void servedBuildIsNewer();
        },
        // A message this build cannot read: the server may run a newer one, so offer the reload (F89).
        onUnreadableMessage: () => {
          void servedBuildIsNewer();
        },
      }),
  );

  useEffect(() => {
    const retry = () => {
      client.retryNow();
    };
    window.addEventListener("online", retry);
    return () => {
      window.removeEventListener("online", retry);
    };
  }, [client]);

  useEffect(
    () => () => {
      client.dispose();
    },
    [client],
  );

  return <ThreadLiveContext.Provider value={client}>{children}</ThreadLiveContext.Provider>;
}
