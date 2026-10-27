import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listContentVersions, listWorkflows, type WorkflowListing } from "../../../../api/content/workflowsApi";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { useLoad } from "../../../../shared/loading/useLoad";
import { formatCollectionVersionRef } from "../../../../shared/references/contentReferences";
import { appPaths } from "../../../../shared/routing/appPaths";
import { useSubmission } from "../../../../shared/state/useSubmission";
import AppButton from "../../../../ui/buttons/AppButton";
import EmptyState from "../../../../ui/feedback/EmptyState";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import StatusMessage from "../../../../ui/feedback/StatusMessage";
import ChoiceCard from "../../../../ui/forms/ChoiceCard";
import Field from "../../../../ui/forms/Field";
import FieldGroup from "../../../../ui/forms/FieldGroup";
import { FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../../ui/styles/formStyles";
import { useCorpusSelection } from "../../../sources/corpus/corpusSelectionContext";
import { versionLabel } from "../../data/versionLabels";
import EarlierRuns from "./EarlierRuns";
import type { PreparationViewProps } from "../preparationView";
import { startRun } from "../startCommands";
import type { RunIntent, ThreadSubject } from "../threadIntent";
import DocumentSetField from "./DocumentSetField";
import { runTitle } from "./runTitle";

/** A project before its first change set: no content version, so no Workflows; a free Thread opens the content. */
const NO_CONTENT_YET: Promise<WorkflowListing | null> = Promise.resolve(null);
const FREE_THREAD = "";

/**
 * Preparing a run (F31, F28, F30; SB-08, SB-14): what it works on, earlier runs on that
 * document, the Workflow, and Start. The content version is a detail: the newest unless
 * chosen. The Workflows offered are the content version's, in the server's order; which of
 * them fit the context is the server's `prepare` (ADR-0032 D7), not a rule of this view.
 */
export default function RunPreparation({ intent, requestKey, onStarted }: PreparationViewProps<RunIntent>) {
  const { t, i18n } = useTranslation();
  const { projectId } = intent;
  const loadVersions = useCallback((signal: AbortSignal) => listContentVersions(projectId, signal), [projectId]);
  const { state: versions, reload } = useLoad(loadVersions);
  const [chosenCommit, setChosenCommit] = useState<string | null>(null);
  // The documents belong to this preparation; another content version keeps them.
  const [entries, setEntries] = useState<readonly ThreadSubject[]>(intent.entries);

  if (versions.status !== "loaded") return <LoadStatus state={versions} loadingLabel={t("threads.prepare.run.loadingVersions")} onRetry={reload} />;
  const commit = chosenCommit ?? versions.value[0]?.commit ?? null;
  return (
    <RunSetup key={commit ?? ""} intent={intent} requestKey={requestKey} onStarted={onStarted} commit={commit} entries={entries} onEntriesChange={setEntries}>
      {versions.value.length > 1 ? (
        <details className="text-sm">
          <summary className="app-text-muted cursor-pointer">{t("threads.prepare.run.versions")}</summary>
          <Field label={t("threads.prepare.run.contentVersion")} hint={t("threads.prepare.run.contentVersionHint")} className="mt-2">
            {(control) => (
              <select {...control} className={FORM_SELECT_CLASS} value={commit ?? ""} onChange={(event) => { setChosenCommit(event.target.value); }}>
                {versions.value.map((version, index) => (
                  <option key={version.commit} value={version.commit}>
                    {versionLabel(version, index === 0 ? [t("threads.prepare.run.newest")] : [], i18n.resolvedLanguage)}
                  </option>
                ))}
              </select>
            )}
          </Field>
        </details>
      ) : null}
    </RunSetup>
  );
}

interface RunSetupProps extends PreparationViewProps<RunIntent> {
  /** `null`: the project has no content version yet. */
  commit: string | null;
  entries: readonly ThreadSubject[];
  onEntriesChange: (entries: readonly ThreadSubject[]) => void;
  /** The versions disclosure, shown above Start. */
  children: React.ReactNode;
}

function RunSetup({ intent, requestKey, onStarted, commit, entries, onEntriesChange, children }: RunSetupProps) {
  const { t } = useTranslation();
  const { projectId } = intent;
  const { selectedCorpus } = useCorpusSelection();
  const loadWorkflows = useCallback(
    (signal: AbortSignal) => (commit === null ? NO_CONTENT_YET : listWorkflows(projectId, commit, signal)),
    [projectId, commit],
  );
  const { state: listing, reload } = useLoad(loadWorkflows);
  const [picked, setPicked] = useState<string | null>(null);
  const { state: submission, submit } = useSubmission();

  if (listing.status !== "loaded") return <LoadStatus state={listing} loadingLabel={t("threads.prepare.run.loadingWorkflows")} onRetry={reload} />;
  const workflows = listing.value?.workflows ?? [];
  const reference = picked ?? (workflows.some((candidate) => candidate.reference === intent.workflow) ? intent.workflow : null) ?? FREE_THREAD;
  const workflow = workflows.find((candidate) => candidate.reference === reference) ?? null;
  const title = runTitle(workflow?.name ?? null, entries, t);
  const starting = submission.status === "submitting" || submission.status === "succeeded";

  const start = () => {
    submit(async () => {
      const thread = await startRun({
        projectId,
        title,
        workflow: workflow?.reference ?? null,
        contentVersion: listing.value?.version ?? null,
        corpusVersion: selectedCorpus === null ? null : formatCollectionVersionRef(selectedCorpus.latestVersion),
        entries,
        requestKey,
      });
      onStarted(thread.threadId);
    });
  };

  return (
    <div className="space-y-5">
      <section className="space-y-2" aria-labelledby={`${requestKey}-documents`}>
        <h3 id={`${requestKey}-documents`} className="app-title text-sm font-semibold">{t("threads.prepare.run.worksOn")}</h3>
        {selectedCorpus === null ? (
          <p className={FORM_HELP_TEXT_CLASS}>{entries.length === 0 ? t("threads.prepare.run.noCorpus") : entries.map((entry) => entry.label).join(", ")}</p>
        ) : (
          <DocumentSetField entries={entries} corpusVersion={selectedCorpus.latestVersion} onChange={onEntriesChange} disabled={starting} />
        )}
      </section>
      {entries[0] === undefined ? null : <EarlierRuns projectId={projectId} subject={entries[0]} />}
      <FieldGroup legend={t("threads.prepare.run.workflow")} className="space-y-2" disabled={starting}>
        {workflows.map((candidate) => (
          <ChoiceCard
            key={candidate.reference}
            name={`${requestKey}-workflow`}
            checked={reference === candidate.reference}
            onChoose={() => { setPicked(candidate.reference); }}
            title={`${candidate.name} · ${t("threads.prepare.run.steps", { count: candidate.stepCount })}`}
            description={candidate.description}
            aside={<Link to={appPaths.workflow(candidate.reference)} className="app-link text-xs">{t("threads.prepare.run.openWorkflow")}</Link>}
          />
        ))}
        <ChoiceCard
          name={`${requestKey}-workflow`}
          checked={reference === FREE_THREAD}
          onChoose={() => { setPicked(FREE_THREAD); }}
          title={t("threads.prepare.run.free")}
          description={t("threads.prepare.run.freeHint")}
        />
        {listing.value === null ? (
          <StatusMessage tone="info" title={t("threads.prepare.run.noContentTitle")}>
            <p>{t("threads.prepare.run.noContentBody")}</p>
          </StatusMessage>
        ) : workflows.length === 0 ? (
          <EmptyState size="small">{t("threads.prepare.run.noWorkflows")}</EmptyState>
        ) : null}
      </FieldGroup>
      {children}
      <p className={FORM_HELP_TEXT_CLASS}>
        {t("threads.prepare.run.title", { title })} {selectedCorpus === null ? null : t("threads.prepare.run.corpus", { corpus: selectedCorpus.name })}{" "}
        {t("threads.prepare.run.hostHint")}
      </p>
      {submission.status === "failed" ? <ErrorNotice error={submission.error} /> : null}
      <div className="flex justify-end">
        <AppButton variant="primary" size="sm" onClick={start} disabled={starting}>
          {starting ? t("threads.prepare.starting") : t("threads.prepare.run.start")}
        </AppButton>
      </div>
    </div>
  );
}
