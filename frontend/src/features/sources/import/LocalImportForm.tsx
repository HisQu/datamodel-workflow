import { useCallback, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { proposeJsonLines, readImportRoute, type CorpusImportRoute, type ImportMode } from "../../../api/content/corporaApi";
import { uploadDocuments } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { UiError } from "../../../errors/uiError";
import { chosenProjectDecision, useProjects } from "../../../projects/projectContext";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import { useEntryState, WorkspaceLink } from "../../../shell/workspace";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import Field from "../../../ui/forms/Field";
import FileDropzone from "../../../ui/forms/FileDropzone";
import type { PickedFiles } from "../../../ui/forms/pickedFiles";
import { FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import HelpArticleLink from "../../help/HelpArticleLink";
import { isJsonLinesFile, isTemplateText, openTargetCorpus, runCorpusImport, segmentationTemplateText, type CorpusImportOutcome } from "./corpusImport";
import CorpusTargetFields from "./CorpusTargetFields";
import ImportResultSummary from "./ImportResultSummary";
import ImportSubmit, { type ImportBlocker } from "./ImportSubmit";
import ImportWorkflowField from "./ImportWorkflowField";
import { shipsImport, useCorpusTarget, useImportWorkflow, useUploadWorkflow, workflowBlocker, type ImportFormProps } from "./importSetup";
import SourceImportSummary, { type SourceImportOutcome } from "./SourceImportSummary";
import { uploadArchive, withoutGitFolder } from "./uploadArchive";

const IMPORT_MODES: readonly ImportMode[] = ["upsert", "replace_all"];

type Outcome =
  | { readonly kind: "jsonLines"; readonly result: CorpusImportOutcome }
  /** The JSON Lines file became a proposal for the corpus's curators; `null`: it changed nothing. */
  | { readonly kind: "proposal"; readonly changeSetId: string | null }
  | SourceImportOutcome;

/**
 * Lokal (web-app.md WA-9, F16): a file or a folder from this PC. Documents are uploaded and
 * run through the import Workflow in a Thread. The first upload into a corpus chooses it and
 * creates the corpus's upload source; later uploads run that one, which the form shows. One JSON
 * Lines file is imported directly, with the segmentation given here, or, into a corpus that
 * holds documents and that the person does not curate, proposed to its curators (Q-30): the
 * server's import route says which before the person submits.
 */
export default function LocalImportForm({ projectId, corpusId, onStarted }: ImportFormProps) {
  const { t } = useTranslation();
  const corpus = useCorpusTarget("local", projectId, corpusId, "fromInput");
  const update = useImportWorkflow("local", projectId);
  const pinned = useUploadWorkflow(corpus.existingCorpusId);
  const projects = useProjects();
  const [picked, setPicked] = useEntryState<PickedFiles | null>("import.local.files", null);
  const [mode, setMode] = useEntryState<ImportMode>("import.local.mode", "upsert");
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const { state, submit } = useSubmission();
  // What goes up: the picked files but those in Git's own folder, which decide the route too.
  const uploaded = withoutGitFolder(picked?.files ?? [], picked?.name ?? null);
  const jsonLines = picked !== null && isJsonLinesFile(uploaded.documents);
  // The route is asked again for each version of the corpus: a direct import may have filled it meanwhile.
  const existing = corpus.fields.corpora.find((candidate) => candidate.corpusId === corpus.existingCorpusId);
  const route = useImportRoute(jsonLines && existing !== undefined ? existing.corpusId : null, existing?.latestVersion.commit ?? null);
  const proposes = route.status === "loaded" && route.value === "proposal";
  // A first upload with a Workflow DMW doesn't ship binds a custom import: that needs Manage people.
  const firstUploadWorkflow = pinned.state.status === "loaded" && pinned.state.value === null ? update.workflow : null;
  const customImport = !jsonLines && firstUploadWorkflow !== null && !shipsImport(firstUploadWorkflow);

  const pick = (next: PickedFiles | null) => {
    setPicked(next);
    setOutcome(null);
    // Documents take the converter's segments; JSON Lines are cut by rules, and an untouched template follows that.
    const nextJsonLines = next !== null && isJsonLinesFile(withoutGitFolder(next.files, next.name).documents);
    if (next !== null && (!nextJsonLines || isTemplateText(corpus.draft.segmentationText))) {
      corpus.setDraft({ ...corpus.draft, segmentationText: segmentationTemplateText(nextJsonLines ? "flat" : "fromInput") });
    }
  };
  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const target = corpus.target();
    // A corpus with uploads runs the Workflow its first upload pinned; only a first upload chooses.
    const workflow = (pinned.state.status === "loaded" ? pinned.state.value : null) ?? update.workflow?.reference ?? null;
    if (picked === null || target === null) return;
    setOutcome(null);
    submit(async () => {
      try {
        const first = uploaded.documents[0];
        if (jsonLines && proposes && target.kind === "existingCorpus" && first !== undefined) {
          const file = first;
          // The server takes a title of up to 200 characters.
          const title = t("sources.import.proposalTitle", { name: file.path }).slice(0, 200);
          const changeSetId = await proposeJsonLines(target.corpus.corpusId, file.file, mode, title, target.newSegmentation);
          setOutcome({ kind: "proposal", changeSetId });
        } else if (jsonLines && first !== undefined) {
          const result = await runCorpusImport(target, first.file, mode);
          setOutcome({ kind: "jsonLines", result });
          corpus.imported(result.corpusId, "flat");
        } else if (workflow !== null) {
          const opened = await openTargetCorpus(target);
          const archive = uploadArchive(uploaded.documents.map((file) => ({ path: file.path, content: file.file })));
          const upload = await uploadDocuments(opened.corpusId, archive, workflow);
          setOutcome({ kind: "upload", corpusName: opened.name, upload });
          corpus.imported(opened.corpusId, "fromInput");
        }
        setPicked(null);
      } finally {
        // A corpus created before a failed import exists all the same.
        corpus.reloadCorpora();
      }
    });
  };
  const blocker: ImportBlocker | null = picked === null || uploaded.documents.length === 0 ? "chooseFiles" : (jsonLines ? routeBlocker(route) : workflowBlocker(update, pinned.state)) ?? (corpus.nameMissing ? "nameCorpus" : null);

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <fieldset disabled={state.status === "submitting"} className="space-y-4">
        <Field label={t("sources.import.files")} actions={<HelpArticleLink article="localImport" />}>
          {(control) => <FileDropzone control={control} picked={picked} onPick={pick} hint={t("sources.import.filesHint")} />}
        </Field>
        {picked === null ? null : <p className={FORM_HELP_TEXT_CLASS}>{t(proposes ? "sources.import.asProposal" : jsonLines ? "sources.import.asJsonLines" : "sources.import.asDocuments")}</p>}
        {uploaded.leftOut === 0 ? null : <p className={FORM_HELP_TEXT_CLASS}>{t("sources.import.gitFolderLeftOut", { count: uploaded.leftOut })}</p>}
        <CorpusTargetFields {...corpus.fields} jsonLines={jsonLines} />
        {jsonLines ? (
          <Field label={t("sources.import.mode")}>
            {(control) => (
              <select {...control} className={FORM_SELECT_CLASS} value={mode} onChange={(event) => { setMode(IMPORT_MODES.find((candidate) => candidate === event.target.value) ?? "upsert"); }}>
                {IMPORT_MODES.map((importMode) => <option key={importMode} value={importMode}>{t(`sources.import.modes.${importMode}`)}</option>)}
              </select>
            )}
          </Field>
        ) : <ImportWorkflowField projectId={projectId} choice={update} pinned={pinned.state.status === "loaded" ? pinned.state.value : null} />}
        {customImport ? <p className={FORM_HELP_TEXT_CLASS}>{t("sources.import.customImport")}</p> : null}
      </fieldset>
      {state.status === "failed" ? (
        // A body that arrived too slowly is not too large: it gets its own reason, not "split it".
        isReceiveDeadline(state.error) ? <ErrorNotice error={state.error} title={t("sources.import.uploadTimedOut.title")} message={t("sources.import.uploadTimedOut.message")} /> : <ErrorNotice error={state.error} />
      ) : null}
      {outcome?.kind === "jsonLines" ? <ImportResultSummary outcome={outcome.result} /> : outcome?.kind === "proposal" ? <ProposalSummary changeSetId={outcome.changeSetId} /> : outcome === null ? null : <SourceImportSummary projectId={projectId} outcome={outcome} onStarted={onStarted} />}
      <ImportSubmit label={state.status === "submitting" ? t("sources.import.importing") : t(proposes ? "sources.import.submitProposal" : jsonLines ? "sources.import.submit" : "sources.import.submitRun")} blocker={blocker} submitting={state.status === "submitting"} requires={customImport ? chosenProjectDecision(projects, "manage_curators") : undefined} />
    </form>
  );
}

/**
 * How a JSON Lines file goes into an existing corpus at its `version` (`GET /corpora/{id}/import-route`),
 * asked again when the version moves; a new corpus takes it directly.
 */
function useImportRoute(corpusId: string | null, version: string | null) {
  const load = useCallback(
    (signal: AbortSignal): Promise<CorpusImportRoute> => (corpusId === null || version === null ? Promise.resolve("direct") : readImportRoute(corpusId, signal)),
    [corpusId, version],
  );
  return useLoad(load).state;
}

function routeBlocker(route: LoadState<unknown>): ImportBlocker | null {
  return route.status === "loading" ? "importRouteLoading" : route.status === "failed" ? "importRouteFailed" : null;
}

/** A proposed import: where its curators decide it, or that the file changed nothing. */
function ProposalSummary({ changeSetId }: { changeSetId: string | null }) {
  const { t } = useTranslation();
  if (changeSetId === null) return <StatusMessage tone="info">{t("sources.import.proposalUnchanged")}</StatusMessage>;
  return (
    <StatusMessage tone="success">
      {t("sources.import.proposed")}{" "}
      <WorkspaceLink route={appPaths.importProposal(changeSetId)} className="app-link underline">{t("sources.import.openProposal")}</WorkspaceLink>
    </StatusMessage>
  );
}

/** The server refused the upload because its body did not arrive within its receive deadline. */
function isReceiveDeadline(error: UiError): boolean {
  return error.kind === "problem" && error.problem.details["rule"] === "receive_deadline";
}
