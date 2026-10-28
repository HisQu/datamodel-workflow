import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { readAuthoredItem, type AuthoredItem } from "../../../../api/content/authoring/processAuthoringApi";
import { readChangeSetHead } from "../../../../api/content/changeSetsApi";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../../api/threads/liveMessages";
import { answerHumanStep, newClientKey } from "../../../../api/threads/threadsApi";
import { useLoad } from "../../../../shared/loading/useLoad";
import { appPaths } from "../../../../shared/routing/appPaths";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import ItemEditForm from "../../../processAuthoring/ItemEditForm";
import { ChangeSetStepContext, type ChangeSetStep } from "../../../processAuthoring/draft/changeSetStep";
import { useAuthoringOptions } from "../../../processAuthoring/draft/authoringOptions";
import { hasEditForm } from "../../../processAuthoring/itemEditForms";
import { useUserPreferences } from "../../../profile/preferences/userPreferences";
import WorkflowEditMode from "../../../workflows/edit/WorkflowEditMode";
import { useThreadProcess } from "../../data/useThreadProcess";
import { editedItemOf } from "../../entries/humanStepResponse";
import { useThreadContext } from "../threadPageContext";

interface EditStepViewProps {
  readonly entry: ThreadEntry;
  readonly payload: HumanStepRequestedPayload;
}

/**
 * The "Edit an item" step's view (ADR-0031 D2): today's form or editor for the item the step
 * names, at its exact version. Saving the form answers the step with the change set it saved
 * into; the review tail then decides it in this Thread. Opening the view writes nothing.
 */
export default function EditStepView({ entry, payload }: EditStepViewProps) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const reference = editedItemOf(payload);
  const load = useCallback((signal: AbortSignal) => (reference === null ? Promise.resolve(null) : readAuthoredItem(reference, signal)), [reference]);
  const { state, reload } = useLoad(load);
  const step = useMemo<ChangeSetStep>(
    () => ({
      answer: async (changeSetId) => {
        const head = await readChangeSetHead(changeSetId);
        await answerHumanStep(threadId, {
          answersEntry: entry.number,
          comment: null,
          choice: null,
          result: { output_kind: "change_set", change_set_id: changeSetId, head, collection: "project_content" },
          clientRequestId: newClientKey(),
        });
      },
    }),
    [threadId, entry.number],
  );

  if (reference === null) return <p className={FORM_HELP_TEXT_CLASS}>{t("threads.editStep.noItem")}</p>;
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const item = state.value;
  if (item === null) return null;
  return (
    <ChangeSetStepContext.Provider value={step}>
      <EditorOf item={item} projectId={overview.projectId} />
    </ChangeSetStepContext.Provider>
  );
}

function EditorOf({ item, projectId }: { item: AuthoredItem; projectId: string }) {
  const { t } = useTranslation();
  const kind = item.content?.kind;
  if (kind === "workflow") return <WorkflowEditorOf reference={item.reference} projectId={projectId} />;
  if (!hasEditForm(kind)) {
    return (
      <p className="text-sm">
        {t("authoring.edit.withAgent")}{" "}
        <Link to={appPaths.item(item.reference)} className="app-link underline">{t("authoring.edit.openItem")}</Link>
      </p>
    );
  }
  return <FormWithOptions item={item} projectId={projectId} />;
}

function FormWithOptions({ item, projectId }: { item: AuthoredItem; projectId: string }) {
  const { t } = useTranslation();
  const { state, reload } = useAuthoringOptions(projectId);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("authoring.loadingOptions")} onRetry={reload} />;
  return <ItemEditForm key={item.reference} item={item} projectId={projectId} options={state.value} />;
}

/** A Workflow is edited in its graph editor, here in the step (AU-6). */
function WorkflowEditorOf({ reference, projectId }: { reference: string; projectId: string }) {
  const { t } = useTranslation();
  const process = useThreadProcess(reference, projectId);
  const density = useUserPreferences().preferences.workflowGraphDensity;
  if (process.state.status !== "loaded") return <LoadStatus state={process.state} loadingLabel={t("workflows.edit.loading")} onRetry={process.reload} />;
  if (process.state.value === null) return null;
  // Leaving the editor leaves the step waiting; the step's own controls stay above.
  // The step has no density control of its own: its graph shows the user's default (F76).
  return <WorkflowEditMode projectId={projectId} reference={reference} process={process.state.value} density={density} />;
}
