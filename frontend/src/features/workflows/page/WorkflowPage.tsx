import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";
import { readThread } from "../../../api/threads/threadsApi";
import { useLiveThread } from "../../threads/live/threadLiveContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths, WORKFLOW_THREAD_PARAMETER } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { parseCollectionVersionRef, parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { useProjects } from "../../../projects/projectContext";
import CopyReference from "../../../ui/content/CopyReference";
import { useProcess, type ProcessScope } from "../data/useProcess";
import WorkflowEditMode from "../edit/WorkflowEditMode";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import type { WorkflowGraphDensity } from "../../../api/userPreferencesApi";
import { useUserPreferences } from "../../profile/preferences/userPreferences";
import {
  EDIT_MODE,
  PROCESS_DENSITY_PARAMETER,
  PROCESS_DISPLAY_PARAMETER,
  PROCESS_MODE_PARAMETER,
  processDensityOf,
  processDisplayOf,
  type ProcessDisplay,
} from "../view/processDisplay";
import ProcessView from "../view/ProcessView";
import WorkflowActions from "./WorkflowActions";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { useTabTitle } from "../../../shell/workspace";

/**
 * `/workflows/<item id>@<version>`: one Workflow version, pipeline first (P-14); with
 * `?thread=<id>`, a Thread's run of it (F103), each step with its state in that Thread and
 * a link to it there.
 */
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
  const densityDefault = useUserPreferences().preferences.workflowGraphDensity;
  const density = processDensityOf(searchParams.get(PROCESS_DENSITY_PARAMETER), densityDefault);
  const editing = searchParams.get(PROCESS_MODE_PARAMETER) === EDIT_MODE;
  const projectId = useProjects().selectedProjectId;
  const run = useThreadRun(searchParams.get(WORKFLOW_THREAD_PARAMETER), reference);
  // A Thread's run reads its project items as the Thread does, at its bound content version (F103).
  const { state, reload } = useProcess(reference, run?.scope ?? null);
  useTabTitle(state.status === "loaded" ? state.value.workflow.name : null);
  // Edit mode is reached by its address: the edit Thread's manual way opens it (F51).
  const closeEditing = () => {
    setSearchParams(
      (current) => {
        const updated = new URLSearchParams(current);
        updated.delete(PROCESS_MODE_PARAMETER);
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

  // The density belongs to this view; the preference is only the default (F76).
  const setDensity = (next: WorkflowGraphDensity) => {
    setSearchParams(
      (current) => {
        const updated = new URLSearchParams(current);
        updated.set(PROCESS_DENSITY_PARAMETER, next);
        return updated;
      },
      { replace: true },
    );
  };

  return (
    <div className="space-y-4 py-4">
      <LoadStatus state={state} loadingLabel={t("workflows.view.loading")} loadingClassName="py-10" onRetry={reload} />
      {state.status === "loaded" ? (
        <>
          <header className="space-y-1">
            <h2 className="app-title text-xl font-bold">{state.value.workflow.name}</h2>
            {state.value.workflow.description === "" ? null : <p className="app-text-muted max-w-3xl text-sm">{state.value.workflow.description}</p>}
            <p className="app-text-muted flex items-center gap-1 text-xs">
              <Link to={appPaths.item(reference)} className="app-link underline">{t("workflows.view.definition")}</Link>
              <CopyReference value={reference} />
            </p>
            {run === null ? null : (
              <p className="text-sm">
                <Link to={appPaths.thread(run.threadId)} className="app-link underline">{t("workflows.view.inThread", { title: run.title })}</Link>
              </p>
            )}
            {projectId === null || editing ? null : (
              <WorkflowActions projectId={projectId} reference={reference} name={state.value.workflow.name} />
            )}
          </header>
          {editing && projectId !== null ? (
            <WorkflowEditMode projectId={projectId} reference={reference} process={state.value} density={density} onClose={closeEditing} />
          ) : (
            <ProcessView
              process={state.value}
              display={display}
              onDisplayChange={setDisplay}
              density={density}
              onDensityChange={setDensity}
              progress={run?.progress ?? null}
              stepLinkInThread={run === null ? null : (progressKey) => appPaths.threadStep(run.threadId, progressKey)}
              canvas="page"
              contextProjectId={projectId}
            />
          )}
        </>
      ) : null}
    </div>
  );
}

interface ThreadRun {
  readonly threadId: string;
  readonly title: string;
  readonly progress: Readonly<Record<string, StepProgressState>>;
  readonly scope: ProcessScope;
}

/**
 * The Thread's run of this Workflow version: the server's overview, then its live state as the
 * Thread moves on; `null` without one, or when the Thread runs another version.
 */
function useThreadRun(threadId: string | null, reference: string): ThreadRun | null {
  const load = useCallback((signal: AbortSignal) => (threadId === null ? Promise.resolve(null) : readThread(threadId, signal)), [threadId]);
  const { state } = useLoad(load);
  const thread = state.status === "loaded" ? state.value : null;
  // Follow from the overview's last entry: only the state is needed, not the earlier entries.
  const live = useLiveThread(threadId ?? "", thread === null ? null : thread.lastEntryNumber);
  if (thread === null || thread.workflow !== reference) return null;
  return {
    threadId: thread.threadId,
    title: thread.title,
    progress: live?.state?.workflow_progress ?? thread.workflowProgress,
    scope: { projectId: thread.projectId, commit: parseCollectionVersionRef(thread.bindings.content_version)?.commit ?? null },
  };
}
