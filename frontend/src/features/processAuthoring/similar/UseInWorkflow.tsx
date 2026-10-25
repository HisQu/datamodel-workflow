import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listWorkflows } from "../../../api/content/workflowsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import ModalShell from "../../../ui/overlays/ModalShell";
import type { ProcessSearchItem } from "./processSearchApi";

/** Carry the exact selected version to an existing Workflow's local draft. */
export default function UseInWorkflow({ projectId, item, onClose }: { projectId: string; item: ProcessSearchItem; onClose: () => void }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const { state, reload } = useLoad(load);
  const workflows = state.status === "loaded" ? state.value.workflows.filter((workflow) => workflow.reference.split("@")[0] !== item.itemId) : [];
  return (
    <ModalShell title={t("authoring.similar.use")} subtitle={item.name} onClose={onClose} size="lg">
      {state.status === "loading" ? <LoadingIndicator label={t("authoring.similar.loading")} /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} /> : null}
      {state.status === "loaded" && workflows.length === 0 ? <p className="app-text-muted text-sm">{t("authoring.similar.noWorkflows")}</p> : null}
      <ul className="space-y-2">
        {workflows.map((workflow) => (
          <li key={workflow.reference}><Link className="app-link text-sm underline" to={appPaths.workflowEdit(workflow.reference, item.reference)}>{workflow.name}</Link></li>
        ))}
      </ul>
    </ModalShell>
  );
}
