import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { useProjects } from "../../../projects/projectContext";
import AppButton from "../../../ui/buttons/AppButton";
import AskTheAgentDialog from "../../processAuthoring/agent/AskTheAgentDialog";
import { useProcess } from "../data/useProcess";
import WorkflowEditMode from "../edit/WorkflowEditMode";
import { EDIT_MODE, PROCESS_DISPLAY_PARAMETER, PROCESS_MODE_PARAMETER, processDisplayOf, type ProcessDisplay } from "../view/processDisplay";
import ProcessView from "../view/ProcessView";

/** `/workflows/<item id>@<version>`: one Workflow version, pipeline first (P-14). */
export default function WorkflowPage() {
  const { t } = useTranslation();
  const { workflowAddress = "" } = useParams();
  // A Workflow is always one exact version (FR-WF-2); the form is the same as a document's.
  if (parseDocumentVersionRef(workflowAddress) === null) {
    return <ErrorNotice error={{ kind: "invalidAddress", address: appPaths.workflow(workflowAddress) }} className="py-6" />;
  }
  return <WorkflowVersion key={workflowAddress} reference={workflowAddress} title={t("sections.workflows")} />;
}

function WorkflowVersion({ reference, title }: { reference: string; title: string }) {
  const { t } = useTranslation();
  const [searchParams, setSearchParams] = useSearchParams();
  const display = processDisplayOf(searchParams.get(PROCESS_DISPLAY_PARAMETER));
  const editing = searchParams.get(PROCESS_MODE_PARAMETER) === EDIT_MODE;
  const projectId = useProjects().selectedProjectId;
  const [asking, setAsking] = useState(false);
  const { state, reload } = useProcess(reference);
  const setEditing = (next: boolean) => {
    setSearchParams(
      (current) => {
        const updated = new URLSearchParams(current);
        if (next) {
          updated.set(PROCESS_MODE_PARAMETER, EDIT_MODE);
        } else {
          updated.delete(PROCESS_MODE_PARAMETER);
        }
        return updated;
      },
      { replace: true },
    );
  };
  const setDisplay = (next: ProcessDisplay) => {
    setSearchParams(
      (current) => {
        const updated = new URLSearchParams(current);
        if (next === "graph") {
          updated.delete(PROCESS_DISPLAY_PARAMETER);
        } else {
          updated.set(PROCESS_DISPLAY_PARAMETER, next);
        }
        return updated;
      },
      { replace: true },
    );
  };

  return (
    <div className="space-y-4 py-4">
      <nav className="text-xs" aria-label={t("workflows.view.breadcrumb")}>
        <Link to={appPaths.workflows()} className="app-link underline">{title}</Link>
      </nav>
      {state.status === "loading" ? <LoadingIndicator label={t("workflows.view.loading")} className="py-10" /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} /> : null}
      {state.status === "loaded" ? (
        <>
          <header className="space-y-1">
            <h2 className="app-title text-xl font-bold">{state.value.workflow.name}</h2>
            {state.value.workflow.description === "" ? null : <p className="app-text-muted max-w-3xl text-sm">{state.value.workflow.description}</p>}
            <p className="app-text-muted text-xs">
              <span className="break-all font-mono">{reference}</span>
              {" · "}
              <Link to={appPaths.item(reference)} className="app-link underline">{t("workflows.view.definition")}</Link>
            </p>
            {projectId === null || editing ? null : (
              <div className="flex flex-wrap gap-2 pt-1">
                <AppButton variant="primary" size="sm" onClick={() => { setEditing(true); }}>{t("workflows.edit.open")}</AppButton>
                <AppButton variant="secondary" size="sm" onClick={() => { setAsking(true); }}>{t("authoring.ask.button")}</AppButton>
              </div>
            )}
          </header>
          {editing && projectId !== null ? (
            <WorkflowEditMode projectId={projectId} reference={reference} process={state.value} onClose={() => { setEditing(false); }} />
          ) : (
            <ProcessView process={state.value} display={display} onDisplayChange={setDisplay} progress={null} stepLinkInThread={null} graphClassName="app-card overflow-hidden" graphFitsHeight={true} />
          )}
          {asking && projectId !== null ? (
            <AskTheAgentDialog projectId={projectId} subject={{ kind: "item", itemKind: "workflow", name: state.value.workflow.name, reference }} onClose={() => { setAsking(false); }} />
          ) : null}
        </>
      ) : null}
    </div>
  );
}
