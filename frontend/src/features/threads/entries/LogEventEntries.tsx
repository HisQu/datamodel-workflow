import { WorkspaceLink } from "../../../shell/workspace";
import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import type {
  ForkOfferedPayload,
  ForkOriginPayload,
  HostChangedPayload,
  HostingChangedPayload,
  OutcomeNoticePayload,
  ProblemPayload,
  SettingsChangedPayload,
  ThreadBindings,
  ThreadEntry,
  ThreadStartedPayload,
  WorkflowEventPayload,
} from "../../../api/threads/liveMessages";
import { acceptForkOffer } from "../../../api/threads/threadHostingApi";
import { newClientKey } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { parseThreadEntryRef } from "../../../shared/references/threadReferences";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import { notifyThreadListChanged } from "../data/threadListEvents";
import BoundVersions from "../../versions/labels/BoundVersions";
import { MergedChangeSet } from "../../reviews";
import { workflowEventKey } from "./workflowEventWords";
import EntryLink from "./EntryLink";
import { stepDisplayStatesOf } from "../../../api/threads/threadDecoders";
import { useThreadContext } from "../page/threadPageContext";
import { describeUiError } from "../../../errors/errorDescriptions";
import { refusalOfProblem } from "../../../api/access/decisions";
import BlockedState from "../../../ui/feedback/BlockedState";
import RouteNotReady from "./RouteNotReady";
import { routeNotReadyOf } from "./routeReadiness";
import ChooseAgent from "../hosting/ChooseAgent";
import RecordAgain from "./RecordAgain";
import { recordedProblemError } from "./recordedProblems";
import { useRouteName } from "./routeNames";

/** Entries that record what happened to the Thread rather than what was said in it. */

export function ThreadStartedBody({ payload }: { payload: ThreadStartedPayload }) {
  const { t } = useTranslation();
  const { overview, workflowName, workflowNameOf } = useThreadContext();
  // A Workflow by its name, never its version reference (P-F): the Thread's own, or another,
  // such as one left by a switch (F126), among the content version's Workflows.
  const name =
    payload.workflow === null
      ? null
      : ((payload.workflow === overview.workflow ? workflowName : null) ?? workflowNameOf(payload.workflow));
  const workflow =
    name === null ? t("threads.events.withSomeWorkflow") : t("threads.events.withWorkflow", { workflow: name });
  return (
    <>
      {t("threads.events.started", { title: payload.title })}{" "}
      {payload.workflow === null ? t("threads.events.free") : workflow}
    </>
  );
}

export function ForkOriginBody({ payload }: { payload: ForkOriginPayload }) {
  const { t } = useTranslation();
  const { nameOf } = useThreadContext();
  const parent = parseThreadEntryRef(payload.parent);
  return (
    <>
      {t("threads.events.forkedBy", { user: nameOf(payload.by) })}{" "}
      {parent === null ? (
        payload.parent
      ) : (
        <WorkspaceLink
          className="app-link app-link-cue-away"
          route={appPaths.thread(parent.threadId, parent.number)}
          title={payload.parent}
        >
          {t("threads.header.forkOfEntry", { number: parent.number })}
        </WorkspaceLink>
      )}
      <CopyReference value={payload.parent} className="ml-1 inline-flex align-middle" />
      {payload.offer_entry === null ? null : ` ${t("threads.events.fromOffer", { entry: payload.offer_entry })}`}
      {payload.continue_with_step === null
        ? null
        : ` ${t("threads.events.continuesWith", { step: payload.continue_with_step })}`}
    </>
  );
}

/** What the Run runs with now, by the names the "Runs with" row shows; the PC's permission profile under Details. */
/** The host's settings: a change of its own, or the ones a host change carries (one stored event, 26 Nov). */
export function SettingsChangedBody({
  user,
  by,
  payload,
}: {
  user: string;
  by: "you" | undefined;
  payload: Pick<SettingsChangedPayload, "settings" | "bindings">;
}) {
  const { t } = useTranslation();
  const route = useRouteName(payload.settings.route);
  const profile = payload.settings.permission_profile;
  return (
    <>
      {t("threads.events.settingsChanged", { user, route: route ?? t("threads.events.noRoute"), context: by })}
      <BindingsDetails bindings={payload.bindings} workflow={null}>
        <DefinitionListItem term={t("threads.turn.permissionProfile")}>{profile}</DefinitionListItem>
      </BindingsDetails>
    </>
  );
}

/** A Workflow event in one line; `byRunner`: the runner wrote it, as a skip on the way to a run's step (PC-4). */
export function WorkflowEventBody({ payload, byRunner }: { payload: WorkflowEventPayload; byRunner: boolean }) {
  const { t } = useTranslation();
  const { overview, stepName, stepNameIn, workflowNameOf } = useThreadContext();
  // A Workflow by its name, never its version reference (P-F).
  const named = (workflow: string | null | undefined) =>
    workflow === null || workflow === undefined ? "" : (workflowNameOf(workflow) ?? t("threads.switch.someWorkflow"));
  const left = payload.from_workflow ?? null;
  // A switch (F126) names the step of the Workflow left, by that Workflow's names.
  const after =
    left === null || payload.after_step === null || payload.after_step === undefined
      ? null
      : stepNameIn(left, payload.after_step);
  const deferred = payload.step_key !== null && stepDisplayStatesOf(overview.detail)[payload.step_key] === "deferred";
  const key = workflowEventKey(payload, byRunner, deferred);
  return (
    <>
      {t(`threads.events.workflow.${key === "switched" && after === null ? "switchedUnsettled" : key}`, {
        step: after ?? (payload.step_key === null ? "" : stepName(payload.step_key)),
        workflow: named(payload.workflow),
        from: named(left),
        to: named(payload.workflow),
      })}
    </>
  );
}

export function HostChangedBody({ payload }: { payload: HostChangedPayload }) {
  const { t } = useTranslation();
  const { nameOf, currentUserId } = useThreadContext();
  // The viewer reads "von Ihnen", never "von Sie" (F155).
  const context =
    payload.to_user === currentUserId ? "toYou" : payload.from_user === currentUserId ? "fromYou" : undefined;
  return (
    <>{t("threads.events.hostChanged", { from: nameOf(payload.from_user), to: nameOf(payload.to_user), context })}</>
  );
}

/**
 * What became of a change set this Thread proposed or reviews (ADR-0026 slice 2c), and the way up to the entry that draws
 * it, its review step's or else its newest proposal's: there the decided review reads with its decisions (#242).
 */
export function OutcomeNoticeBody({ payload }: { payload: OutcomeNoticePayload }) {
  const { t } = useTranslation();
  const { nameOf, currentUserId, changeSetReviewAt, changeSetOutputAt } = useThreadContext();
  const output = changeSetOutputAt(payload.change_set_id);
  const shownAt = changeSetReviewAt(payload.change_set_id) ?? output?.entry ?? null;
  // A corpus import's merge is the corpus's new version, which the Run's next steps and every document picker read; its
  // import page lists the documents it brought, each opening in Documents (walk 12, N17).
  const corpusMerged = (
    <p>
      {t("threads.events.corpusMerged")}{" "}
      <WorkspaceLink route={appPaths.importProposal(payload.change_set_id)} className="app-link underline">
        {t("threads.events.corpusMergedOpen")}
      </WorkspaceLink>
    </p>
  );
  const merged =
    payload.outcome !== "merge" ? null : output?.collection === "corpus" ? (
      corpusMerged
    ) : (
      <MergedChangeSet changeSetId={payload.change_set_id} />
    );
  return (
    <>
      {/* The viewer's own decision reads "Sie haben …", never "Sie hat …", as the log's other lines (F155). */}
      {t(`threads.events.outcome.${payload.outcome}`, {
        by: nameOf(payload.by),
        context: payload.by === currentUserId ? "you" : undefined,
      })}
      {shownAt === null ? null : (
        <>
          {" "}
          <EntryLink entry={shownAt}>{t("reviews.inThread.openDecided")}</EntryLink>
        </>
      )}
      {/* What the merge made, where the Run ends (3 Dec, Johannes 11:21: "why does my version not update"). */}
      {merged}
    </>
  );
}

export function HostingChangedBody({ payload }: { payload: HostingChangedPayload }) {
  const { t } = useTranslation();
  return (
    <>
      {t("threads.events.hostingLine", {
        change: t(`threads.events.hosting.${payload.change}`),
        reason: t(`threads.events.hostingReasons.${payload.reason}`),
      })}
    </>
  );
}

/**
 * A problem in one line (F67: shorter): what went wrong and the server's own sentence for
 * this case. A refusal says its reason and who can open it, as everywhere (GS-8); a reason
 * the web words itself, its words. Without an agent chosen, its host chooses one right here.
 */
export function ProblemBody({ payload, entry }: { payload: ProblemPayload; entry?: number }) {
  const { t } = useTranslation();
  const description = describeUiError(recordedProblemError(payload.problem));
  const refused = refusalOfProblem(payload.problem.details, null);
  const missing = payload.problem.details["missing"];
  const needsRoute = Array.isArray(missing) && missing.includes("route");
  const notReady = routeNotReadyOf(payload.problem);
  return (
    <div className="flex flex-wrap items-center gap-x-2 text-sm">
      {notReady?.reason === "not_logged_in" ? null : (
        <span className="app-status-text-error font-semibold">
          {t(description.titleKey, description.messageValues)}
        </span>
      )}
      {notReady !== null ? (
        <RouteNotReady problem={notReady} />
      ) : refused !== null ? (
        <BlockedState decision={refused} />
      ) : (
        <span>
          {payload.problem.detail === "" || (description.ownReason && description.technicalDetailFolded !== true)
            ? t(description.messageKey, description.messageValues)
            : payload.problem.detail}
        </span>
      )}
      {/* A reason worded here keeps the server's own sentence where it names what to fix, such as the items a hold names. */}
      {refused === null &&
      notReady === null &&
      description.ownReason &&
      description.technicalDetail !== null &&
      description.technicalDetailFolded !== true ? (
        <span className="app-text-muted">{description.technicalDetail}</span>
      ) : null}
      {needsRoute ? <ChooseAgent /> : null}
      {entry === undefined ? null : <RecordAgain problemEntry={entry} />}
    </div>
  );
}

/** A fork offered to someone; the recipient forks there in one action (T-9). */
export function ForkOfferedBody({ entry, payload }: { entry: ThreadEntry; payload: ForkOfferedPayload }) {
  const { t } = useTranslation();
  const { nameOf, currentUserId, overview } = useThreadContext();
  const navigate = useNavigate();
  const [clientRequestId] = useState(newClientKey);
  const { state, submit } = useSubmission();
  const forMe = payload.to_user === currentUserId;

  const accept = () => {
    submit(async () => {
      const fork = await acceptForkOffer(
        entry.thread_id,
        entry.number,
        t("threads.fork.defaultTitle", { title: overview.title, entry: payload.at_entry }),
        clientRequestId,
      );
      notifyThreadListChanged();
      void navigate(appPaths.thread(fork.threadId));
    });
  };

  return (
    <div className="space-y-2">
      <p>{t("threads.events.forkOffered", { user: nameOf(payload.to_user), entry: payload.at_entry })}</p>
      {forMe ? (
        <AppButton variant="primary" size="sm" disabled={state.status === "submitting"} onClick={accept}>
          {t("threads.events.acceptForkOffer")}
        </AppButton>
      ) : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </div>
  );
}

/** The versions the Thread works on (threads.md T-3), by their labels; the exact references stay
 * copyable under Details (ADR-0033 D1, F29). */
function BindingsDetails({
  bindings,
  workflow,
  children,
}: {
  bindings: ThreadBindings;
  workflow: string | null;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const { overview, workflowName } = useThreadContext();
  return (
    <details className="mt-0.5">
      <summary className="app-link cursor-pointer text-[11px]">{t("threads.turn.details")}</summary>
      <div className="mt-1 space-y-1">
        <dl>{children}</dl>
        <BoundVersions
          projectId={overview.projectId}
          workflow={
            workflow === null
              ? null
              : { reference: workflow, name: workflow === overview.workflow ? workflowName : null }
          }
          contentVersion={bindings.content_version}
          corpusVersion={bindings.corpus_version}
        />
        {bindings.subject === null ? null : (
          <dl>
            <DefinitionListItem term={t("threads.versions.subject")} valueClassName="break-all font-mono">
              {bindings.subject}
            </DefinitionListItem>
          </dl>
        )}
      </div>
    </details>
  );
}
