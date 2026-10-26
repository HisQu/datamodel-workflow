import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { ImportMode } from "../../../api/content/corporaApi";
import { uploadDocuments } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import FieldHelpLink from "../../../ui/forms/FieldHelpLink";
import FileDropzone from "../../../ui/forms/FileDropzone";
import type { PickedFiles } from "../../../ui/forms/pickedFiles";
import { FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { GUIDE_ARTICLES } from "../../guide/guideArticles";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";
import { corpusTargetDraft, importTargetOf, isJsonLinesFile, isTemplateText, openTargetCorpus, runCorpusImport, segmentationTemplateText, type CorpusImportOutcome, type CorpusTargetDraft } from "./corpusImport";
import CorpusTargetFields from "./CorpusTargetFields";
import ImportResultSummary from "./ImportResultSummary";
import SourceImportSummary, { type SourceImportOutcome } from "./SourceImportSummary";
import UpdateWorkflowField from "./UpdateWorkflowField";
import { chosenWorkflow, useUpdateWorkflows } from "./updateWorkflows";
import { uploadArchive } from "./uploadArchive";

const IMPORT_MODES: readonly ImportMode[] = ["upsert", "replace_all"];

type Outcome = { readonly kind: "jsonLines"; readonly result: CorpusImportOutcome } | SourceImportOutcome;

/** Lokal (web-app.md WA-5): a file or a folder from this PC, in the formats the import already takes. */
export default function LocalImportForm({ projectId, onImported }: { projectId: string; onImported: () => void }) {
  const { t } = useTranslation();
  const { corpora, selectedCorpus, selectCorpus, reloadCorpora } = useCorpusSelection();
  const existingCorpora = corpora?.status === "loaded" ? corpora.value : [];
  const workflows = useUpdateWorkflows(projectId);
  const [picked, setPicked] = useState<PickedFiles | null>(null);
  const [draft, setDraft] = useState<CorpusTargetDraft>(() => corpusTargetDraft(selectedCorpus?.corpusId ?? null, "fromInput"));
  const [segmentationInvalid, setSegmentationInvalid] = useState(false);
  const [mode, setMode] = useState<ImportMode>("upsert");
  const [workflowChoice, setWorkflowChoice] = useState("");
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const { state, submit } = useSubmission();
  const jsonLines = picked !== null && isJsonLinesFile(picked.files);
  const candidates = workflows.state.status === "loaded" ? workflows.state.value : [];
  const workflow = chosenWorkflow(workflowChoice, candidates);
  const blockedByWorkflow = picked !== null && !jsonLines && workflow === null;

  const pick = (next: PickedFiles | null) => {
    setPicked(next);
    setOutcome(null);
    // An untouched template follows what is imported: JSON Lines are cut by rules, converters bring their segments.
    if (next !== null && isTemplateText(draft.segmentationText)) {
      setDraft({ ...draft, segmentationText: segmentationTemplateText(isJsonLinesFile(next.files) ? "flat" : "fromInput") });
    }
  };
  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const target = importTargetOf(draft, existingCorpora, projectId);
    setSegmentationInvalid(target === "invalidSegmentation");
    if (picked === null || target === null || target === "invalidSegmentation") return;
    setOutcome(null);
    submit(async () => {
      try {
        if (jsonLines && picked.files[0] !== undefined) {
          const result = await runCorpusImport(target, picked.files[0].file, mode);
          setOutcome({ kind: "jsonLines", result });
          selectCorpus(result.corpusId);
          setDraft(corpusTargetDraft(result.corpusId, "flat"));
        } else if (workflow !== null) {
          const corpus = await openTargetCorpus(target);
          const archive = uploadArchive(picked.files.map((file) => ({ path: file.path, content: file.file })));
          const upload = await uploadDocuments(corpus.corpusId, archive, workflow);
          setOutcome({ kind: "upload", corpusName: corpus.name, upload });
          selectCorpus(corpus.corpusId);
          setDraft(corpusTargetDraft(corpus.corpusId, "fromInput"));
        }
        setPicked(null);
        onImported();
      } finally {
        // A corpus created before a failed import exists all the same.
        reloadCorpora();
      }
    });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <fieldset disabled={state.status === "submitting"} className="space-y-4">
        <Field label={t("sources.import.files")} actions={<FieldHelpLink href={GUIDE_ARTICLES.importFolderLayout}>{t("sources.import.folderHelp")}</FieldHelpLink>}>
          {(control) => <FileDropzone control={control} picked={picked} onPick={pick} hint={t("sources.import.filesHint")} />}
        </Field>
        {picked === null ? null : <p className={FORM_HELP_TEXT_CLASS}>{t(jsonLines ? "sources.import.asJsonLines" : "sources.import.asDocuments")}</p>}
        <CorpusTargetFields draft={draft} onChange={setDraft} corpora={existingCorpora} segmentationInvalid={segmentationInvalid} allowReplaceSegmentation={jsonLines} />
        {jsonLines ? (
          <Field label={t("sources.import.mode")}>
            {(control) => (
              <select {...control} className={FORM_SELECT_CLASS} value={mode} onChange={(event) => { setMode(IMPORT_MODES.find((candidate) => candidate === event.target.value) ?? "upsert"); }}>
                {IMPORT_MODES.map((importMode) => <option key={importMode} value={importMode}>{t(`sources.import.modes.${importMode}`)}</option>)}
              </select>
            )}
          </Field>
        ) : picked === null ? null : (
          <details className="space-y-3">
            <summary className="app-label cursor-pointer list-item">{t("sources.import.advanced")}</summary>
            <LoadStatus state={workflows.state} loadingLabel={t("common.loading")} onRetry={workflows.reload} />
            {candidates.length > 0 ? <UpdateWorkflowField workflows={candidates} value={workflow} onChange={setWorkflowChoice} /> : null}
          </details>
        )}
        {blockedByWorkflow && workflows.state.status === "loaded" ? <p className="app-error-text text-sm">{t("sources.import.noWorkflow")}</p> : null}
      </fieldset>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      {outcome?.kind === "jsonLines" ? <ImportResultSummary outcome={outcome.result} /> : outcome === null ? null : <SourceImportSummary outcome={outcome} />}
      <AppButton type="submit" variant="primary" disabled={state.status === "submitting" || picked === null || blockedByWorkflow}>
        {state.status === "submitting" ? t("sources.import.importing") : t("sources.import.submit")}
      </AppButton>
    </form>
  );
}
