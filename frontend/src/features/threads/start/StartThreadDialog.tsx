import { useCallback, useState } from "react";
import { shortReference } from "../../../shared/references/shortReferences";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { listContentVersions, listWorkflows, openProjectContent, type WorkflowListing, type WorkflowSummary } from "../../../api/content/workflowsApi";
import { newClientKey, startThread } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useProjects } from "../../../projects/projectContext";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { formatCollectionVersionRef, type DocumentVersionRef } from "../../../shared/references/contentReferences";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { useCorpusSelection } from "../../sources/corpus/corpusSelectionContext";
import { notifyThreadListChanged } from "../data/threadListEvents";
import { BESIDE_SOURCE_QUERY } from "../beside/besidePanes";
import EntriesSection from "./EntriesSection";
import { entryBindings } from "./entrySelection";

/** The document a Thread is started on ("Start Thread with…" on a source page, UX §4.6). */
export interface ThreadSubject {
  readonly document: DocumentVersionRef;
  readonly label: string;
  readonly segmentPath?: string;
}

interface StartThreadDialogProps {
  subject: ThreadSubject | null;
  /** A Workflow `VersionRef` to preselect, where the chosen model version lists it. */
  workflow?: string;
  onClose: () => void;
}

const FREE_THREAD = "";
/** A project before its first change set: no model version, so no Workflows; a free Thread opens the content. */
const NO_CONTENT_YET: Promise<WorkflowListing | null> = Promise.resolve(null);

/**
 * Start a Thread from a Workflow at an exact version, or a free one (FR-THREAD-1, FR-WF-2,
 * FR-WF-4). The model version fixes which Workflow versions are offered, and is the
 * Thread's content binding (threads.md T-3); the corpus is the one chosen in Sources.
 */
export default function StartThreadDialog({ subject, workflow, onClose }: StartThreadDialogProps) {
  const { t } = useTranslation();
  const { selectedProjectId } = useProjects();
  const [entries, setEntries] = useState<readonly ThreadSubject[]>(subject === null ? [] : [subject]);

  // A portal: the sidebar that opens it is transformed, which would confine a fixed overlay.
  return createPortal(
    <ModalShell title={t("threads.start.title")} subtitle={entries.length === 0 ? undefined : t("threads.start.onEntries", { count: entries.length })} onClose={onClose} size="xl">
      {selectedProjectId === null ? (
        <p className="app-text-muted text-sm">{t("threads.list.chooseProject")}</p>
      ) : (
        <StartThreadForm projectId={selectedProjectId} subject={subject} workflow={workflow} onClose={onClose} entries={entries} onEntriesChange={setEntries} />
      )}
    </ModalShell>,
    document.body,
  );
}

interface EntrySelectionProps {
  entries: readonly ThreadSubject[];
  onEntriesChange: (entries: readonly ThreadSubject[]) => void;
}

function StartThreadForm({ projectId, subject, workflow, onClose, entries, onEntriesChange }: { projectId: string } & StartThreadDialogProps & EntrySelectionProps) {
  const { t, i18n } = useTranslation();
  const loadVersions = useCallback((signal: AbortSignal) => listContentVersions(projectId, signal), [projectId]);
  const { state: versions, reload } = useLoad(loadVersions);
  const [chosenCommit, setChosenCommit] = useState<string | null>(null);

  if (versions.status === "loading") {
    return <LoadingIndicator label={t("threads.start.loadingVersions")} />;
  }
  if (versions.status === "failed") {
    return <ErrorNotice error={versions.error} onRetry={reload} />;
  }
  const newest = versions.value[0];
  if (newest === undefined) {
    return <WorkflowChoice projectId={projectId} commit={null} subject={subject} preset={workflow} onClose={onClose} entries={entries} onEntriesChange={onEntriesChange} />;
  }
  const commit = chosenCommit ?? newest.commit;
  return (
    <div className="space-y-4">
      <label className="block text-sm">
        <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.modelVersion")}</span>
        <select className={FORM_SELECT_CLASS} value={commit} onChange={(event) => { setChosenCommit(event.target.value); }}>
          {versions.value.map((version, index) => (
            <option key={version.commit} value={version.commit}>
              {index === 0 ? `${t("threads.start.newest")} · ` : ""}
              {version.message === "" ? shortReference("gitObject", version.commit) : version.message} · {formatDateTime(version.committedAt, i18n.resolvedLanguage)}
            </option>
          ))}
        </select>
      </label>
      <WorkflowChoice key={commit} projectId={projectId} commit={commit} subject={subject} preset={workflow} onClose={onClose} entries={entries} onEntriesChange={onEntriesChange} />
    </div>
  );
}

interface WorkflowChoiceProps extends EntrySelectionProps {
  projectId: string;
  /** `null`: the project has no model version yet. */
  commit: string | null;
  subject: ThreadSubject | null;
  preset: string | undefined;
  onClose: () => void;
}

function WorkflowChoice({ projectId, commit, subject: initialSubject, preset, onClose, entries, onEntriesChange }: WorkflowChoiceProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { selectedCorpus } = useCorpusSelection();
  const loadWorkflows = useCallback(
    (signal: AbortSignal) => (commit === null ? NO_CONTENT_YET : listWorkflows(projectId, commit, signal)),
    [projectId, commit],
  );
  const { state: listing, reload } = useLoad(loadWorkflows);
  // `null` until the user picks: the preset where this model version lists it, else a free Thread.
  const [pickedReference, setWorkflowReference] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [clientRequestId] = useState(newClientKey);
  const { state: submission, submit } = useSubmission();

  if (listing.status === "loading") {
    return <LoadingIndicator label={t("threads.start.loadingWorkflows")} />;
  }
  if (listing.status === "failed") {
    return <ErrorNotice error={listing.error} onRetry={reload} />;
  }
  const workflows = listing.value?.workflows ?? [];
  const workflowReference = pickedReference ?? (workflows.some((candidate) => candidate.reference === preset) ? preset : undefined) ?? FREE_THREAD;
  const workflow: WorkflowSummary | undefined = workflows.find((candidate) => candidate.reference === workflowReference);
  const subject = entries[0] ?? initialSubject;
  const baseTitle = workflow?.name ?? (subject === null ? t("threads.start.freeTitle") : t("threads.start.subjectTitle", { document: subject.label }));
  const singleTitle = (subject?.segmentPath === undefined ? baseTitle : workflow === undefined ? `${baseTitle} #${subject.segmentPath}` : `${baseTitle} · ${subject.label} #${subject.segmentPath}`).slice(0, 200);
  const suggestedTitle = entries.length > 1 ? t("threads.start.entriesTitle", { title: workflow?.name ?? t("threads.start.freeTitle"), count: entries.length }).slice(0, 200) : singleTitle;
  const chosenTitle = title.trim() === "" ? suggestedTitle : title.trim();
  const starting = submission.status === "submitting";

  const start = () => {
    submit(async () => {
      const contentVersion = listing.value?.version ?? (await openProjectContent(projectId));
      const thread = await startThread({
        projectId,
        title: chosenTitle,
        workflow: workflow?.reference ?? null,
        bindings: {
          content_version: contentVersion,
          corpus_version: selectedCorpus === null ? null : formatCollectionVersionRef(selectedCorpus.latestVersion),
          ...entryBindings(entries),
        },
        clientRequestId,
      });
      notifyThreadListChanged();
      onClose();
      const path = appPaths.thread(thread.threadId);
      void navigate(subject === null ? path : `${path}?${BESIDE_SOURCE_QUERY}`);
    });
  };

  return (
    <div className="space-y-4">
      <fieldset className="space-y-2">
        <legend className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.workflow")}</legend>
        <WorkflowOption
          checked={workflowReference === FREE_THREAD}
          onChoose={() => { setWorkflowReference(FREE_THREAD); }}
          title={t("threads.start.freeOption")}
          description={t("threads.start.freeOptionHint")}
        />
        {workflows.map((candidate) => (
          <WorkflowOption
            key={candidate.reference}
            checked={workflowReference === candidate.reference}
            onChoose={() => { setWorkflowReference(candidate.reference); }}
            title={`${candidate.name} · ${t("threads.start.steps", { count: candidate.stepCount })}`}
            description={candidate.description}
            reference={candidate.reference}
          />
        ))}
        {listing.value === null ? (
          <StatusMessage tone="info" title={t("threads.start.noContentTitle")}>
            <p>{t("threads.start.noContentBody")}</p>
            <p className="mt-2">
              <Link to={appPaths.workflows()} className="app-link" onClick={onClose}>{t("threads.start.openLibrary")}</Link>
            </p>
          </StatusMessage>
        ) : workflows.length === 0 ? (
          <p className={FORM_HELP_TEXT_CLASS}>{t("threads.start.noWorkflows")}</p>
        ) : null}
      </fieldset>
      {entries.length === 0 || selectedCorpus === null ? null : <EntriesSection entries={entries} corpusVersion={selectedCorpus.latestVersion} onChange={onEntriesChange} disabled={starting} />}
      <label className="block text-sm">
        <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.threadTitle")}</span>
        <input className={FORM_CONTROL_CLASS} value={title} placeholder={suggestedTitle} maxLength={200} onChange={(event) => { setTitle(event.target.value); }} />
      </label>
      <p className={FORM_HELP_TEXT_CLASS}>
        {selectedCorpus === null ? t("threads.start.noCorpus") : t("threads.start.corpus", { corpus: selectedCorpus.name })}{" "}
        {t("threads.start.hostHint")}
      </p>
      {submission.status === "failed" ? <ErrorNotice error={submission.error} /> : null}
      <div className="flex justify-end gap-2 pt-2">
        <AppButton variant="secondary" size="sm" onClick={onClose} disabled={starting}>{t("common.cancel")}</AppButton>
        <AppButton variant="primary" size="sm" onClick={start} disabled={starting}>
          {starting ? t("threads.start.starting") : t("threads.start.submit")}
        </AppButton>
      </div>
    </div>
  );
}

interface WorkflowOptionProps {
  checked: boolean;
  onChoose: () => void;
  title: string;
  description: string;
  reference?: string;
}

function WorkflowOption({ checked, onChoose, title, description, reference }: WorkflowOptionProps) {
  return (
    <label className={`app-choice-card flex cursor-pointer items-start gap-3 p-3 ${checked ? "app-choice-card-selected" : ""}`}>
      <input type="radio" name="workflow" className="app-choice-input mt-1" checked={checked} onChange={onChoose} />
      <span className="min-w-0 space-y-0.5">
        <span className="app-choice-title block text-sm">{title}</span>
        {description === "" ? null : <span className="app-choice-description block text-xs">{description}</span>}
      </span>
      {reference === undefined ? null : <CopyReference value={reference} className="ml-auto shrink-0" />}
    </label>
  );
}
