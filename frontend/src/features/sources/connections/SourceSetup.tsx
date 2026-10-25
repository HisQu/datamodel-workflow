import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { CorpusSummary } from "../../../api/content/corporaApi";
import { listHostedSources, readProjectWorkspace } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import ConnectionSetup from "./ConnectionSetup";
import MirrorSetup from "./MirrorSetup";
import WorkspaceSetup from "./WorkspaceSetup";

/** Setup on the existing Sources route, with the server's current permission split. */
export default function SourceSetup({ projectId, mayChange, mayManage, corpora, onChanged }: { projectId: string; mayChange: boolean; mayManage: boolean; corpora: readonly CorpusSummary[]; onChanged: () => void }) {
  const { t } = useTranslation();
  const load = useCallback(async (signal: AbortSignal) => {
    const [sources, workspace] = await Promise.all([listHostedSources(projectId, signal), readProjectWorkspace(projectId, signal)]);
    return { sources, workspace };
  }, [projectId]);
  const { state, reload, refresh } = useLoad(load);
  const changed = () => { refresh(); onChanged(); };
  return <details className="app-card space-y-4 p-4">
    <summary className="app-title cursor-pointer font-semibold">{t("sources.setup.title")}</summary>
    {state.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
    {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} /> : null}
    {state.status !== "loaded" ? null : <div className="space-y-5">
      {mayManage ? <MirrorSetup projectId={projectId} sources={state.value.sources} onChanged={changed} /> : null}
      <WorkspaceSetup projectId={projectId} sources={state.value.sources} workspace={state.value.workspace} mayChange={mayChange} onChanged={changed} />
      {mayManage ? <ConnectionSetup projectId={projectId} sources={state.value.sources} corpora={corpora} onChanged={changed} /> : null}
    </div>}
  </details>;
}
