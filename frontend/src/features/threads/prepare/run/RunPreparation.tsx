import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { CollectionVersionSummary } from "../../../../api/content/contentDecoders";
import { itemIdOf } from "../../../../api/content/processDefinitions";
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
import FieldGroup from "../../../../ui/forms/FieldGroup";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import { useCorpusSelection } from "../../../sources/corpus/corpusSelectionContext";
import EarlierRuns from "./EarlierRuns";
import RunVersions from "./RunVersions";
import type { PreparationViewProps } from "../preparationView";
import { startRun } from "../startCommands";
import type { RunIntent, ThreadSubject } from "../threadIntent";
import DocumentSetField from "./DocumentSetField";
import { entryBindings } from "./entrySelection";
import { runTitle } from "./runTitle";
import StartPlan from "./StartPlan";
import { usePreparedStart } from "./usePreparedStart";

/** A project before its first change set: no content version, so no Workflows; a free Thread opens the content. */
const NO_CONTENT_YET: Promise<WorkflowListing | null> = Promise.resolve(null);
const FREE_THREAD = "";
const NO_VALUES: Readonly<Record<string, unknown>> = {};

/**
 * Preparing a run (F31, F28, F30; SB-08, SB-14): what it works on, earlier runs on that
 * document, the Workflow, and Start. The content version is a detail: the newest unless
 * chosen. The Workflows offered are the content version's, in the server's order; which of
 * them fit the context is the server's `prepare` (ADR-0032 D7), not a rule of this view. A
 * picked Workflow shows its steps as the server prepares them for this start, with the
 * values the start gives them (Johannes, 27 Oct, point 8).
 */
export default function RunPreparation({ intent, requestKey, onStarted }: PreparationViewProps<RunIntent>) {
  const { t } = useTranslation();
  const { projectId } = intent;
  const loadVersions = useCallback((signal: AbortSignal) => listContentVersions(projectId, signal), [projectId]);
  const { state: versions, reload } = useLoad(loadVersions);
  // The version the intent names, if any (a page's model version); otherwise the newest.
  const [chosenVersion, setChosenVersion] = useState<string | null>(intent.contentVersion ?? null);
  // The documents and the Workflow (by item) belong to this preparation; another content version keeps them.
  const [entries, setEntries] = useState<readonly ThreadSubject[]>(intent.entries);
  const [pickedItem, setPickedItem] = useState<string | null>(intent.workflow === null ? null : itemIdOf(intent.workflow));

  if (versions.status !== "loaded") return <LoadStatus state={versions} loadingLabel={t("threads.prepare.run.loadingVersions")} onRetry={reload} />;
  const version = versions.value.find((candidate) => candidate.reference === chosenVersion) ?? versions.value[0] ?? null;
  return (
    <RunSetup
      key={version?.commit ?? ""}
      intent={intent}
      requestKey={requestKey}
      onStarted={onStarted}
      versions={versions.value}
      version={version}
      onVersionChange={setChosenVersion}
      entries={entries}
      onEntriesChange={setEntries}
      pickedItem={pickedItem}
      onPick={setPickedItem}
    />
  );
}

interface RunSetupProps extends PreparationViewProps<RunIntent> {
  versions: readonly CollectionVersionSummary[];
  /** `null`: the project has no content version yet. */
  version: CollectionVersionSummary | null;
  onVersionChange: (reference: string) => void;
  entries: readonly ThreadSubject[];
  onEntriesChange: (entries: readonly ThreadSubject[]) => void;
  /** The chosen Workflow's item ID, `FREE_THREAD` for none, `null` before a choice. */
  pickedItem: string | null;
  onPick: (item: string) => void;
}

function RunSetup({ intent, requestKey, onStarted, versions, version, onVersionChange, entries, onEntriesChange, pickedItem, onPick }: RunSetupProps) {
  const commit = version?.commit ?? null;
  const { t } = useTranslation();
  const { projectId } = intent;
  const { selectedCorpus } = useCorpusSelection();
  const loadWorkflows = useCallback(
    (signal: AbortSignal) => (commit === null ? NO_CONTENT_YET : listWorkflows(projectId, commit, signal)),
    [projectId, commit],
  );
  const { state: listing, reload } = useLoad(loadWorkflows);
  const { state: submission, submit } = useSubmission();
  // Values given for one Workflow's inputs: another Workflow starts empty.
  const [given, setGiven] = useState<{ readonly forItem: string | null; readonly values: Readonly<Record<string, unknown>> }>({ forItem: null, values: NO_VALUES });
  const values = given.forItem === pickedItem ? given.values : NO_VALUES;
  // Shipped Workflows for one job (editing, memories) start from their own actions.
  // A Workflow the caller asked for stays, even a shipped one ("Run this Workflow"), by item:
  // at another content version it has another exact version.
  const askedFor = intent.workflow === null ? null : itemIdOf(intent.workflow);
  const workflows = listing.status === "loaded" ? (listing.value?.workflows ?? []).filter((candidate) => candidate.purpose === null || itemIdOf(candidate.reference) === askedFor) : [];
  const workflow = pickedItem === FREE_THREAD ? null : (workflows.find((candidate) => itemIdOf(candidate.reference) === pickedItem) ?? null);
  const contentVersion = listing.status === "loaded" ? (listing.value?.version ?? null) : null;
  const corpusVersion = selectedCorpus === null ? null : formatCollectionVersionRef(selectedCorpus.latestVersion);
  const bindings = useMemo(
    () => (contentVersion === null ? null : { content_version: contentVersion, corpus_version: corpusVersion, ...entryBindings(entries) }),
    [contentVersion, corpusVersion, entries],
  );
  const prepared = usePreparedStart({ projectId, workflow: workflow?.reference ?? null, bindings, values });

  if (listing.status !== "loaded") return <LoadStatus state={listing} loadingLabel={t("threads.prepare.run.loadingWorkflows")} onRetry={reload} />;
  const title = runTitle(workflow?.name ?? null, entries, t);
  const starting = submission.status === "submitting" || submission.status === "succeeded";

  const start = () => {
    submit(async () => {
      const thread = await startRun({
        projectId,
        title,
        workflow: workflow?.reference ?? null,
        contentVersion,
        corpusVersion,
        entries,
        inputValues: workflow === null ? NO_VALUES : values,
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
            checked={workflow?.reference === candidate.reference}
            onChoose={() => { onPick(itemIdOf(candidate.reference)); }}
            title={`${candidate.name} · ${t("threads.prepare.run.steps", { count: candidate.stepCount })}`}
            description={candidate.description}
            aside={<Link to={appPaths.workflow(candidate.reference)} className="app-link text-xs">{t("threads.prepare.run.openWorkflow")}</Link>}
          />
        ))}
        <ChoiceCard
          name={`${requestKey}-workflow`}
          checked={workflow === null}
          onChoose={() => { onPick(FREE_THREAD); }}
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
      {workflow === null ? null : (
        <StartPlan state={prepared} values={values} onValuesChange={(changed) => { setGiven({ forItem: pickedItem, values: changed }); }} disabled={starting} />
      )}
      <RunVersions projectId={projectId} versions={versions} chosen={version?.reference ?? null} workflow={workflow?.reference ?? null} onChoose={onVersionChange} />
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
