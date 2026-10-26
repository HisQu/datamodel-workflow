import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { ImportMode } from "../../../api/content/corporaApi";
import { uploadDocuments } from "../../../api/content/hostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import FieldHelpLink from "../../../ui/forms/FieldHelpLink";
import FileDropzone from "../../../ui/forms/FileDropzone";
import type { PickedFiles } from "../../../ui/forms/pickedFiles";
import { FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { GUIDE_ARTICLES } from "../../guide/guidePaths";
import { isJsonLinesFile, isTemplateText, openTargetCorpus, runCorpusImport, segmentationTemplateText, type CorpusImportOutcome } from "./corpusImport";
import CorpusTargetFields from "./CorpusTargetFields";
import ImportResultSummary from "./ImportResultSummary";
import { useCorpusTarget, useUpdateWorkflow } from "./importSetup";
import SourceImportSummary, { type SourceImportOutcome } from "./SourceImportSummary";
import UpdateWorkflowField from "./UpdateWorkflowField";
import { uploadArchive } from "./uploadArchive";

const IMPORT_MODES: readonly ImportMode[] = ["upsert", "replace_all"];

type Outcome = { readonly kind: "jsonLines"; readonly result: CorpusImportOutcome } | SourceImportOutcome;

/** Lokal (web-app.md WA-5): a file or a folder from this PC, in the formats the import already takes. */
export default function LocalImportForm({ projectId, onImported }: { projectId: string; onImported: () => void }) {
  const { t } = useTranslation();
  const corpus = useCorpusTarget(projectId, "fromInput");
  const update = useUpdateWorkflow(projectId);
  const [picked, setPicked] = useState<PickedFiles | null>(null);
  const [mode, setMode] = useState<ImportMode>("upsert");
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const { state, submit } = useSubmission();
  const jsonLines = picked !== null && isJsonLinesFile(picked.files);
  const blockedByWorkflow = picked !== null && !jsonLines && update.workflow === null;

  const pick = (next: PickedFiles | null) => {
    setPicked(next);
    setOutcome(null);
    // An untouched template follows what is imported: JSON Lines are cut by rules, converters bring their segments.
    if (next !== null && isTemplateText(corpus.draft.segmentationText)) {
      corpus.setDraft({ ...corpus.draft, segmentationText: segmentationTemplateText(isJsonLinesFile(next.files) ? "flat" : "fromInput") });
    }
  };
  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const target = corpus.target();
    const workflow = update.workflow;
    if (picked === null || target === null) return;
    setOutcome(null);
    submit(async () => {
      try {
        if (jsonLines && picked.files[0] !== undefined) {
          const result = await runCorpusImport(target, picked.files[0].file, mode);
          setOutcome({ kind: "jsonLines", result });
          corpus.imported(result.corpusId, "flat");
        } else if (workflow !== null) {
          const opened = await openTargetCorpus(target);
          const archive = uploadArchive(picked.files.map((file) => ({ path: file.path, content: file.file })));
          const upload = await uploadDocuments(opened.corpusId, archive, workflow);
          setOutcome({ kind: "upload", corpusName: opened.name, upload });
          corpus.imported(opened.corpusId, "fromInput");
        }
        setPicked(null);
        onImported();
      } finally {
        // A corpus created before a failed import exists all the same.
        corpus.reloadCorpora();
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
        <CorpusTargetFields {...corpus.fields} allowReplaceSegmentation={jsonLines} />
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
            <UpdateWorkflowField choice={update} />
          </details>
        )}
        {blockedByWorkflow && update.missing ? <p className="app-error-text text-sm">{t("sources.import.noWorkflow")}</p> : null}
      </fieldset>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      {outcome?.kind === "jsonLines" ? <ImportResultSummary outcome={outcome.result} /> : outcome === null ? null : <SourceImportSummary outcome={outcome} />}
      <AppButton type="submit" variant="primary" disabled={state.status === "submitting" || picked === null || blockedByWorkflow}>
        {state.status === "submitting" ? t("sources.import.importing") : t("sources.import.submit")}
      </AppButton>
    </form>
  );
}
