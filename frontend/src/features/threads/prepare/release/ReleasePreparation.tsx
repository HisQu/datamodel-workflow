import { useEntryState, WorkspaceLink } from "../../../../shell/workspace";
import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { useLoad } from "../../../../shared/loading/useLoad";
import { appPaths } from "../../../../shared/routing/appPaths";
import { useSubmission } from "../../../../shared/state/useSubmission";
import AppButton from "../../../../ui/buttons/AppButton";
import BlockedState from "../../../../ui/feedback/BlockedState";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import StatusMessage from "../../../../ui/feedback/StatusMessage";
import ChoiceCard from "../../../../ui/forms/ChoiceCard";
import FieldGroup from "../../../../ui/forms/FieldGroup";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import { contentBindings } from "../../../../api/threads/startDecisionApi";
import { releaseOrder, releasingWorkflows } from "../../../knowledgeData/releases/releaseStart";
import type { PreparationViewProps } from "../preparationView";
import { useStartCheck, useStartHold, withHold } from "../run/startCheck";
import StartHoldNotice from "../run/StartHoldNotice";
import { startRun } from "../startCommands";
import type { ReleaseIntent } from "../threadIntent";

/**
 * "Release…" (K-12, F2, Johannes 27 Oct): releasing is a Workflow run in a Thread. The view
 * offers the Workflows module B would start that give a release, the DMW library's "Release
 * the knowledge data" first, and Start opens its Thread, whose steps ask what, the metadata
 * and where, then a review before the release is made. Start waits for the start route's
 * decision on the chosen Workflow (`start-decision`), the one the Data model page's button
 * reads: whoever may not start it, or not release, sees why with BlockedState before any work.
 */
export default function ReleasePreparation({ intent, requestKey, onStarted }: PreparationViewProps<ReleaseIntent>) {
  const { t } = useTranslation();
  const { projectId } = intent;
  const load = useCallback((signal: AbortSignal) => releasingWorkflows(projectId, signal), [projectId]);
  const { state: listing, reload } = useLoad(load);
  const [picked, setPicked] = useEntryState<string | null>("release.workflow", null);
  const { state: submission, submit } = useSubmission();
  const loaded = listing.status === "loaded" ? listing.value : null;
  const ordered = useMemo(() => (loaded === null ? [] : releaseOrder(loaded.workflows)), [loaded]);
  const workflow = ordered.find((candidate) => candidate.reference === picked) ?? ordered[0];
  const bindings = useMemo(() => (loaded === null ? null : contentBindings(loaded.version)), [loaded]);
  const hold = useStartHold(projectId);
  const startDecision = withHold(
    useStartCheck(projectId, bindings, workflow?.reference ?? null),
    hold.state,
    hold.reload,
  );

  if (listing.status !== "loaded")
    return <LoadStatus state={listing} loadingLabel={t("threads.prepare.run.loadingWorkflows")} onRetry={reload} />;
  if (listing.value === null) {
    return (
      <StatusMessage tone="info" title={t("threads.prepare.release.noContentTitle")}>
        <p>{t("threads.prepare.release.noContentBody")}</p>
      </StatusMessage>
    );
  }
  if (ordered.length === 0) {
    return (
      <StatusMessage tone="info" title={t("threads.prepare.release.noWorkflowTitle")}>
        <p>{t("threads.prepare.release.noWorkflowBody")}</p>
      </StatusMessage>
    );
  }
  const version = listing.value.version;
  const starting = submission.status === "submitting" || submission.status === "succeeded";
  const start = () => {
    if (workflow === undefined) return;
    submit(async () => {
      const thread = await startRun({
        projectId,
        title: t("threads.prepare.release.threadTitle"),
        workflow: workflow.reference,
        contentVersion: version,
        corpusVersion: null,
        entries: [],
        requestKey,
      });
      onStarted(thread.threadId);
    });
  };

  return (
    <div className="space-y-5">
      {startDecision.status === "held" ? <StartHoldNotice hold={startDecision.hold} onRecheck={hold.reload} /> : null}
      <p className={FORM_HELP_TEXT_CLASS}>{t("threads.prepare.release.intro")}</p>
      <FieldGroup legend={t("threads.prepare.run.workflow")} className="space-y-2" disabled={starting}>
        {ordered.map((candidate) => (
          <ChoiceCard
            key={candidate.reference}
            name={`${requestKey}-workflow`}
            checked={workflow?.reference === candidate.reference}
            onChoose={() => {
              setPicked(candidate.reference);
            }}
            title={`${candidate.name} · ${t("threads.prepare.run.steps", { count: candidate.stepCount })}`}
            description={candidate.description}
            aside={
              <WorkspaceLink route={appPaths.workflow(candidate.reference)} className="app-link text-xs">
                {t("threads.prepare.run.openWorkflow")}
              </WorkspaceLink>
            }
          />
        ))}
      </FieldGroup>
      {startDecision.status === "refused" ? <BlockedState decision={startDecision.decision} /> : null}
      {startDecision.status === "failed" ? (
        <ErrorNotice error={startDecision.error} onRetry={startDecision.retry} />
      ) : null}
      {submission.status === "failed" ? <ErrorNotice error={submission.error} /> : null}
      <div className="flex justify-end">
        <AppButton
          variant="primary"
          size="sm"
          onClick={start}
          disabled={starting || startDecision.status !== "clear"}
          unavailable={startDecision.status === "held" ? t("threads.prepare.hold.start") : undefined}
        >
          {starting ? t("threads.prepare.starting") : t("threads.prepare.run.start")}
        </AppButton>
      </div>
    </div>
  );
}
