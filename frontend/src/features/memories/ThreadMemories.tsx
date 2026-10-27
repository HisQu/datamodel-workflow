import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listMemories } from "../../api/threads/memoriesApi";
import { useLoad } from "../../shared/loading/useLoad";
import LoadStatus from "../../ui/feedback/LoadStatus";
import MemoryRow from "./MemoryRow";

/**
 * The memories kept from this Thread (ADR-0031 D5), where they are edited: each with its own
 * small Thread, its wording and what the reader may do. Nothing shows while there are none.
 */
export default function ThreadMemories({ projectId, threadId }: { projectId: string; threadId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listMemories(projectId, null, null, signal, threadId), [projectId, threadId]);
  const { state, reload, refresh } = useLoad(load);
  if (state.status === "failed") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  if (state.status !== "loaded" || state.value.length === 0) return null;
  return (
    <details className="app-card p-3">
      <summary className="app-title cursor-pointer text-sm font-semibold">{t("memories.inThread.title", { count: state.value.length })}</summary>
      <ul className="mt-2 space-y-3">
        {state.value.map((memory) => (
          <MemoryRow key={memory.memoryId} projectId={projectId} memory={memory} onChanged={refresh} />
        ))}
      </ul>
    </details>
  );
}
