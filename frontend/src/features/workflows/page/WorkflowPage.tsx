import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { useProjects } from "../../../projects/projectContext";
import CopyReference from "../../../ui/content/CopyReference";
import { useProcess } from "../data/useProcess";
import WorkflowEditMode from "../edit/WorkflowEditMode";
import { EDIT_MODE, PROCESS_DISPLAY_PARAMETER, PROCESS_MODE_PARAMETER, processDisplayOf, type ProcessDisplay } from "../view/processDisplay";
import ProcessView from "../view/ProcessView";
import WorkflowActions from "./WorkflowActions";

/** `/workflows/<item id>@<version>`: one Workflow version, pipeline first (P-14). */
export default function WorkflowPage() {
  const { workflowAddress = "" } = useParams();
  // A Workflow is always one exact version (FR-WF-2); the form is the same as a document's.
  if (parseDocumentVersionRef(workflowAddress) === null) {
    return <ErrorNotice error={{ kind: "invalidAddress", address: appPaths.workflow(workflowAddress) }} className="py-6" />;
  }
  return <WorkflowVersion key={workflowAddress} reference={workflowAddress} />;
}

function WorkflowVersion({ reference }: { reference: string }) {
  const { t } = useTranslation();
  const [searchParams, setSearchParams] = useSearchParams();
  const display = processDisplayOf(searchParams.get(PROCESS_DISPLAY_PARAMETER));
  const editing = searchParams.get(PROCESS_MODE_PARAMETER) === EDIT_MODE;
  const projectId = useProjects().selectedProjectId;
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
      {state.status === "loading" ? <LoadingIndicator label={t("workflows.view.loading")} className="py-10" /> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} /> : null}
      {state.status === "loaded" ? (
        <>
          <header className="space-y-1">
            <h2 className="app-title text-xl font-bold">{state.value.workflow.name}</h2>
            {state.value.workflow.description === "" ? null : <p className="app-text-muted max-w-3xl text-sm">{state.value.workflow.description}</p>}
            <p className="app-text-muted flex items-center gap-1 text-xs">
              <Link to={appPaths.item(reference)} className="app-link underline">{t("workflows.view.definition")}</Link>
              <CopyReference value={reference} />
            </p>
            {projectId === null || editing ? null : (
              <WorkflowActions projectId={projectId} reference={reference} name={state.value.workflow.name} onEdit={() => { setEditing(true); }} />
            )}
          </header>
          {editing && projectId !== null ? (
            <WorkflowEditMode projectId={projectId} reference={reference} process={state.value} onClose={() => { setEditing(false); }} />
          ) : (
            <ProcessView
              process={state.value}
              display={display}
              onDisplayChange={setDisplay}
              progress={null}
              stepLinkInThread={null}
              canvas="page"
              contextProjectId={projectId}
            />
          )}
        </>
      ) : null}
    </div>
  );
}
