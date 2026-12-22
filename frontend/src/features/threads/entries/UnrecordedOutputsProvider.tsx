import { useCallback, useMemo, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { listUnrecordedOutputs, type UnrecordedOutput } from "../../../api/knowledgeData/knowledgeDataApi";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { UnrecordedOutputsContext, type UnrecordedOutputs } from "./unrecordedOutputs";

/**
 * The Run's outputs whose recording as knowledge data failed and that are still unrecorded, as the server lists them
 * (knowledge-data.md K-2): read once per log, and again when a problem entry arrives, never for a log without one.
 * Which problem is a failed recording is the server's answer; the log does not read it from the problem's words.
 */
export default function UnrecordedOutputsProvider({
  threadId,
  entries,
  children,
}: {
  threadId: string;
  entries: readonly ThreadEntry[];
  children: ReactNode;
}) {
  const problems = entries.filter((entry) => entry.payload.kind === "problem").length;
  const load = useCallback(
    (signal: AbortSignal): Promise<UnrecordedOutput[]> =>
      problems === 0 ? Promise.resolve([]) : listUnrecordedOutputs(threadId, signal),
    [threadId, problems],
  );
  const { t } = useTranslation();
  const { state, reload, refresh } = useLoad(load);
  const value = useMemo<UnrecordedOutputs>(() => {
    const listed = state.status === "loaded" ? state.value : [];
    return { of: (problemEntry) => listed.find((item) => item.problemEntry === problemEntry) ?? null, refresh };
  }, [state, refresh]);
  return (
    <UnrecordedOutputsContext.Provider value={value}>
      {/* Not read is not "nothing to record": the failure says so, with a retry. */}
      {state.status === "failed" ? (
        <ErrorNotice
          error={state.error}
          onRetry={reload}
          compact={true}
          title={t("threads.events.recordAgain.listFailed")}
        />
      ) : null}
      {children}
    </UnrecordedOutputsContext.Provider>
  );
}
