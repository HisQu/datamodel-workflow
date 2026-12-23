import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { uploadDocuments } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { UiError } from "../../../errors/uiError";
import { chosenProjectDecision, useProjects } from "../../../projects/projectContext";
import { useSubmission } from "../../../shared/state/useSubmission";
import { useEntryState } from "../../../shell/workspace";
import Field from "../../../ui/forms/Field";
import FileDropzone from "../../../ui/forms/FileDropzone";
import type { PickedFiles } from "../../../ui/forms/pickedFiles";
import { FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import HelpArticleLink from "../../help/HelpArticleLink";
import {
  isTemplateText,
  openTargetCorpus,
  segmentationTemplateText,
  segmentationText,
  SEGMENTATION_FILE,
  uploadKindOf,
} from "./corpusImport";
import CorpusTargetFields from "./CorpusTargetFields";
import ImportSubmit, { type ImportBlocker } from "./ImportSubmit";
import ImportWorkflowField from "./ImportWorkflowField";
import {
  shipsImport,
  useCorpusTarget,
  useImportWorkflow,
  useUploadWorkflow,
  workflowBlocker,
  type ImportFileKind,
  type ImportFormProps,
} from "./importSetup";
import SourceImportSummary, { type SourceImportOutcome } from "./SourceImportSummary";
import { uploadArchive, withoutGitFolder, type UploadFile } from "./uploadArchive";

/**
 * Lokal (web-app.md WA-9, F16): a file or a folder from this PC, uploaded into the corpus's
 * upload source and imported by a Run of its import Workflow (content.md D-18, M2): documents
 * through a converter, one JSON Lines file of document records as it is. The first upload into
 * a corpus chooses the Workflow, among those that take what was picked, and creates the upload
 * source; later uploads run that one, which the form shows, and files of the other kind wait
 * for another corpus. The upload's answer names the Run, which the preparation turns into.
 */
export default function LocalImportForm({ projectId, corpusId, onStarted }: ImportFormProps) {
  const { t } = useTranslation();
  const corpus = useCorpusTarget("local", projectId, corpusId, "fromInput");
  const projects = useProjects();
  const [picked, setPicked] = useEntryState<PickedFiles | null>("import.local.files", null);
  const [outcome, setOutcome] = useState<SourceImportOutcome | null>(null);
  const { state, submit } = useSubmission();
  // What goes up: the picked files but those in Git's own folder, which decide the kind too.
  const uploaded = withoutGitFolder(picked?.files ?? [], picked?.name ?? null);
  const kind = uploadKindOf(uploaded.documents);
  const jsonLines = picked !== null && kind === "document_records";
  const update = useImportWorkflow("local", projectId, kind);
  const pinned = useUploadWorkflow(corpus.existingCorpusId);
  const pinnedWorkflow = pinned.state.status === "loaded" ? pinned.state.value : null;
  // A first upload with a Workflow DMW doesn't ship binds a custom import: that needs Manage people.
  const firstUploadWorkflow = pinned.state.status === "loaded" && pinnedWorkflow === null ? update.workflow : null;
  const customImport = firstUploadWorkflow !== null && !shipsImport(firstUploadWorkflow);
  // The corpus's uploads take one kind of file; the server refuses the other (`import_kind_mismatch`).
  const pinnedKind = pinnedWorkflow === null ? null : update.kindOf(pinnedWorkflow);
  const otherKind = picked !== null && pinnedKind !== null && pinnedKind !== kind ? pinnedKind : null;

  const pick = (next: PickedFiles | null) => {
    setPicked(next);
    setOutcome(null);
    // Documents take the converter's segments; JSON Lines are cut by rules, and an untouched template follows that.
    const nextJsonLines =
      next !== null && uploadKindOf(withoutGitFolder(next.files, next.name).documents) === "document_records";
    if (next !== null && (!nextJsonLines || isTemplateText(corpus.draft.segmentationText))) {
      corpus.setDraft({
        ...corpus.draft,
        segmentationText: segmentationTemplateText(nextJsonLines ? "flat" : "fromInput"),
      });
    }
  };
  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const target = corpus.target();
    // A corpus with uploads runs the Workflow its first upload pinned; only a first upload chooses.
    const workflow = pinnedWorkflow ?? update.workflow?.reference ?? null;
    if (picked === null || target === null || workflow === null) return;
    setOutcome(null);
    submit(async () => {
      try {
        const opened = await openTargetCorpus(target);
        const pickedFiles: UploadFile[] = uploaded.documents.map((file) => ({ path: file.path, content: file.file }));
        // A new segmentation for an existing corpus goes up beside the records, in place of one among the picked files;
        // the Run brings it (D-6).
        const newSegmentation = jsonLines && target.kind === "existingCorpus" ? target.newSegmentation : null;
        const files =
          newSegmentation === null
            ? pickedFiles
            : [
                ...pickedFiles.filter((file) => file.path !== SEGMENTATION_FILE),
                {
                  path: SEGMENTATION_FILE,
                  content: new Blob([segmentationText(newSegmentation)], { type: "application/json" }),
                },
              ];
        const upload = await uploadDocuments(opened.corpusId, uploadArchive(files), workflow);
        setOutcome({ kind: "upload", corpusName: opened.name, upload });
        corpus.imported(opened.corpusId, jsonLines ? "flat" : "fromInput");
        setPicked(null);
      } finally {
        // A corpus created before a failed upload exists all the same.
        corpus.reloadCorpora();
      }
    });
  };
  const blocker: ImportBlocker | null =
    picked === null || uploaded.documents.length === 0
      ? "chooseFiles"
      : otherKind !== null
        ? otherKindBlocker(otherKind)
        : (workflowBlocker(update, pinned.state) ?? (corpus.nameMissing ? "nameCorpus" : null));

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <fieldset disabled={state.status === "submitting"} className="space-y-4">
        <Field label={t("sources.import.files")} actions={<HelpArticleLink article="localImport" />}>
          {(control) => (
            <FileDropzone control={control} picked={picked} onPick={pick} hint={t("sources.import.filesHint")} />
          )}
        </Field>
        {/* Files this corpus can't take promise no import and offer no segmentation: the reason is beside the button. */}
        {picked === null || otherKind !== null ? null : (
          <p className={FORM_HELP_TEXT_CLASS}>
            {t(jsonLines ? "sources.import.asJsonLines" : "sources.import.asDocuments")}
          </p>
        )}
        {uploaded.leftOut === 0 ? null : (
          <p className={FORM_HELP_TEXT_CLASS}>{t("sources.import.gitFolderLeftOut", { count: uploaded.leftOut })}</p>
        )}
        <CorpusTargetFields {...corpus.fields} jsonLines={jsonLines && otherKind === null} />
        <ImportWorkflowField projectId={projectId} choice={update} pinned={pinnedWorkflow} />
        {customImport ? <p className={FORM_HELP_TEXT_CLASS}>{t("sources.import.customImport")}</p> : null}
      </fieldset>
      {state.status === "failed" ? (
        // A body that arrived too slowly is not too large: it gets its own reason, not "split it".
        isReceiveDeadline(state.error) ? (
          <ErrorNotice
            error={state.error}
            title={t("sources.import.uploadTimedOut.title")}
            message={t("sources.import.uploadTimedOut.message")}
          />
        ) : (
          <ErrorNotice error={state.error} />
        )
      ) : null}
      {outcome === null ? null : <SourceImportSummary projectId={projectId} outcome={outcome} onStarted={onStarted} />}
      <ImportSubmit
        label={state.status === "submitting" ? t("sources.import.importing") : t("sources.import.submitRun")}
        blocker={blocker}
        submitting={state.status === "submitting"}
        requires={customImport ? chosenProjectDecision(projects, "manage_curators") : undefined}
      />
    </form>
  );
}

/** Why files of the other kind can't go into this corpus: its uploads run an import of `taken`. */
function otherKindBlocker(taken: ImportFileKind): ImportBlocker {
  return taken === "document_records" ? "corpusTakesRecords" : "corpusTakesDocuments";
}

/** The server refused the upload because its body did not arrive within its receive deadline. */
function isReceiveDeadline(error: UiError): boolean {
  return error.kind === "problem" && error.problem.details["rule"] === "receive_deadline";
}
