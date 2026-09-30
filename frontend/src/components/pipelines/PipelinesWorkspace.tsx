import React, { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { createApiClient } from "../../api/client";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import { RecipeTask } from "../../threads/recipes";
import RecipeWorkspace from "../threads/RecipeWorkspace";
import PipelineHistory from "./PipelineHistory";
import { FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import "../threads/threads.css";
import "./pipelines.css";

interface Props { onOpenThread: (threadId: string) => void }

/** Pipelines and thread generation share the recipe revision owner. */
export default function PipelinesWorkspace(props: Props) {
  const { userId, accountLoadFailed } = useAuth();
  const { t } = useTranslation();
  if (!userId) return <section className="pipelines-page" aria-label={t("pipelines.title")}>
    <p role={accountLoadFailed ? "alert" : "status"}>
      {t(accountLoadFailed ? "threads.accountUnavailable" : "threads.loadingList")}
    </p>
  </section>;
  return <OwnerPipelinesWorkspace key={userId} ownerId={userId} {...props} />;
}

function OwnerPipelinesWorkspace({ ownerId, onOpenThread }: Props & { ownerId: string }) {
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const { t } = useTranslation();
  const api = useMemo(() => createApiClient(fetchJSON), [fetchJSON]);
  const [params, setParams] = useSearchParams();
  const task: RecipeTask = params.get("pipeline_task") === "annotation" ? "annotation" : "datamodel";
  const selectTask = (next: string) => setParams(previous => {
    const updated = new URLSearchParams(previous);
    updated.set("pipeline_task", next);
    return updated;
  });
  return <section className="pipelines-page" aria-label={t("pipelines.title")}>
    <header className="pipelines-heading">
      <div><h1>{t("pipelines.title")}</h1><p className="threads-hint">{t("pipelines.help")}</p></div>
      <div><label className={FORM_LABEL_CLASS} htmlFor="pipeline-task">{t("pipelines.task")}</label>
        <select id="pipeline-task" className={FORM_SELECT_CLASS} value={task}
          onChange={event => selectTask(event.target.value)}>
          <option value="datamodel">{t("pipelines.datamodel")}</option>
          <option value="annotation">{t("pipelines.annotation")}</option>
        </select>
      </div>
    </header>
    <div className="pipelines-layout">
      <div className="pipelines-editor">
        <RecipeWorkspace key={`${ownerId}:${activeBranch}:${task}`} api={api} ownerId={ownerId}
          task={task} branch={activeBranch} busy={false} />
      </div>
      <PipelineHistory key={`${ownerId}:${activeBranch}:${task}`} api={api} ownerId={ownerId}
        branch={activeBranch} task={task} onOpenThread={onOpenThread} />
    </div>
  </section>;
}
