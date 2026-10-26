import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { ImportMode } from "../../../api/content/corporaApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";
import {
  parseSegmentationText,
  runCorpusImport,
  segmentationTemplateText,
  segmentationText as formatSegmentation,
  SEGMENTATION_TEMPLATES,
  type CorpusImportOutcome,
  type ImportTarget,
  type SegmentationTemplateName,
} from "./corpusImport";
import ImportResultSummary from "./ImportResultSummary";
import Field from "../../../ui/forms/Field";
import HelpArticleLink from "../../help/HelpArticleLink";
import OptionLabel from "../../../ui/forms/OptionLabel";

const NEW_CORPUS = "";
const IMPORT_MODES: readonly ImportMode[] = ["upsert", "replace_all"];
const TEMPLATE_NAMES = Object.keys(SEGMENTATION_TEMPLATES) as SegmentationTemplateName[];

/**
 * `/documents/import`: import a JSON Lines file of documents (`{"key", "text", "metadata"}` per
 * line) into a new or an existing corpus of the chosen project, with its segmentation
 * (`docs/components/content.md` D-6, D-7). Needs `propose_change` in the project.
 */
export default function CorpusImportPage() {
  const { t } = useTranslation();
  const projects = useProjects();
  const mayImport = chosenProjectPermits(projects, "propose_change");

  return (
    <div className="max-w-2xl space-y-4 p-4">
      <h2 className="app-title text-xl font-bold">{t("sources.import.title")}</h2>
      <p className="app-text-muted text-sm">{t("sources.import.intro")}</p>
      {projects.selectedProjectId !== null && mayImport ? (
        <CorpusImportForm projectId={projects.selectedProjectId} />
      ) : (
        <StatusMessage tone="info">{t("sources.import.notPermitted")}</StatusMessage>
      )}
    </div>
  );
}

function CorpusImportForm({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const { corpora, selectedCorpus, selectCorpus, reloadCorpora } = useCorpusSelection();
  const existingCorpora = corpora?.status === "loaded" ? corpora.value : [];
  const [targetCorpusId, setTargetCorpusId] = useState(selectedCorpus?.corpusId ?? NEW_CORPUS);
  const [newCorpusName, setNewCorpusName] = useState("");
  const [replaceSegmentation, setReplaceSegmentation] = useState(false);
  const [segmentationText, setSegmentationText] = useState(() => segmentationTemplateText("flat"));
  const [segmentationInvalid, setSegmentationInvalid] = useState(false);
  const [mode, setMode] = useState<ImportMode>("upsert");
  const [file, setFile] = useState<File | null>(null);
  const [outcome, setOutcome] = useState<CorpusImportOutcome | null>(null);
  const { state, submit } = useSubmission();
  const targetCorpus = existingCorpora.find((corpus) => corpus.corpusId === targetCorpusId) ?? null;
  const editsSegmentation = targetCorpus === null || replaceSegmentation;

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (file === null) {
      return;
    }
    const segmentation = editsSegmentation ? parseSegmentationText(segmentationText) : null;
    if (editsSegmentation && segmentation === null) {
      setSegmentationInvalid(true);
      return;
    }
    setSegmentationInvalid(false);
    let target: ImportTarget;
    if (targetCorpus !== null) {
      target = { kind: "existingCorpus", corpus: targetCorpus, newSegmentation: segmentation };
    } else if (segmentation !== null) {
      target = { kind: "newCorpus", projectId, name: newCorpusName.trim(), segmentation };
    } else {
      return;
    }
    setOutcome(null);
    submit(async () => {
      try {
        const result = await runCorpusImport(target, file, mode);
        setOutcome(result);
        selectCorpus(result.corpusId);
        // A further import goes to this corpus, not into another new one.
        setTargetCorpusId(result.corpusId);
        setReplaceSegmentation(false);
      } finally {
        // A corpus created before a failed import exists all the same.
        reloadCorpora();
      }
    });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <fieldset disabled={state.status === "submitting"} className={FORM_CARD_TIGHT_CLASS}>
        <div>
          <Field id="import-corpus" label={t("sources.import.corpus")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={targetCorpusId}
                onChange={(event) => {
                  setTargetCorpusId(event.target.value);
                  // Replacing starts again from the newly chosen corpus's segmentation.
                  setReplaceSegmentation(false);
                }}
              >
                {existingCorpora.map((corpus) => (
                  <option key={corpus.corpusId} value={corpus.corpusId}>{corpus.name}</option>
                ))}
                <option value={NEW_CORPUS}>{t("sources.import.newCorpus")}</option>
              </select>
            )}
          </Field>
        </div>
        {targetCorpus === null ? (
          <div>
            <Field id="import-corpus-name" label={t("sources.import.newCorpusName")}>
              {(control) => (
                <input
                  {...control}
                  className={FORM_CONTROL_CLASS}
                  value={newCorpusName}
                  onChange={(event) => {
                    setNewCorpusName(event.target.value);
                  }}
                  required
                />
              )}
            </Field>
          </div>
        ) : (
          <OptionLabel>
            <input
              type="checkbox"
              className="app-checkbox"
              checked={replaceSegmentation}
              onChange={(event) => {
                if (event.target.checked) {
                  setSegmentationText(formatSegmentation(targetCorpus.segmentation));
                }
                setReplaceSegmentation(event.target.checked);
              }}
            />
            {t("sources.import.replaceSegmentation")}
          </OptionLabel>
        )}
        {editsSegmentation ? (
          <SegmentationEditor text={segmentationText} invalid={segmentationInvalid} onChange={setSegmentationText} />
        ) : null}
      </fieldset>

      <fieldset disabled={state.status === "submitting"} className={FORM_CARD_TIGHT_CLASS}>
        <div>
          <Field id="import-file" label={t("sources.import.file")} actions={<HelpArticleLink article="localImport" />}>
            {(control) => (
              <input
                {...control}
                type="file"
                accept=".jsonl,.ndjson,application/x-ndjson,application/jsonl"
                className="app-dropzone block w-full p-3 text-sm"
                onChange={(event) => {
                  setFile(event.target.files?.item(0) ?? null);
                }}
                required
              />
            )}
          </Field>
          <p className={FORM_HELP_TEXT_CLASS}>{t("sources.import.fileHint")}</p>
        </div>
        <div>
          <Field id="import-mode" label={t("sources.import.mode")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={mode}
                onChange={(event) => {
                  setMode(IMPORT_MODES.find((candidate) => candidate === event.target.value) ?? "upsert");
                }}
              >
                {IMPORT_MODES.map((importMode) => (
                  <option key={importMode} value={importMode}>{t(`sources.import.modes.${importMode}`)}</option>
                ))}
              </select>
            )}
          </Field>
        </div>
      </fieldset>

      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      {state.status === "succeeded" && outcome !== null ? <ImportResultSummary outcome={outcome} /> : null}
      <AppButton type="submit" variant="primary" disabled={state.status === "submitting" || file === null}>
        {state.status === "submitting" ? t("sources.import.importing") : t("sources.import.submit")}
      </AppButton>
    </form>
  );
}

interface SegmentationEditorProps {
  text: string;
  invalid: boolean;
  onChange: (text: string) => void;
}

function SegmentationEditor({ text, invalid, onChange }: SegmentationEditorProps) {
  const { t } = useTranslation();

  return (
    <Field
      id="import-segmentation"
      label={t("sources.import.segmentation")}
      hint={invalid ? undefined : t("sources.import.segmentationHint")}
      errors={invalid ? <p className="app-error-text">{t("sources.import.segmentationInvalid")}</p> : undefined}
      actions={TEMPLATE_NAMES.map((name) => (
        <AppButton
          key={name}
          size="xs"
          variant="secondary"
          onClick={() => {
            onChange(segmentationTemplateText(name));
          }}
        >
          {t(`sources.import.templates.${name}`)}
        </AppButton>
      ))}
    >
      {(control) => (
        <textarea
          {...control}
          className={`${FORM_CONTROL_CLASS} font-mono text-xs`}
          rows={10}
          value={text}
          onChange={(event) => {
            onChange(event.target.value);
          }}
          spellCheck={false}
          aria-invalid={invalid}
        />
      )}
    </Field>
  );
}
