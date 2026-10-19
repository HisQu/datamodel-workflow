import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import type {
  ForkOfferedPayload,
  ForkOriginPayload,
  HostChangedPayload,
  HostingChangedPayload,
  ProblemPayload,
  SettingsChangedPayload,
  ThreadEntry,
  ThreadStartedPayload,
  WorkflowEventPayload,
} from "../../../api/threads/liveMessages";
import { acceptForkOffer } from "../../../api/threads/threadHostingApi";
import { newClientKey } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { parseThreadEntryRef } from "../../../shared/references/threadReferences";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { notifyThreadListChanged } from "../data/threadListEvents";
import { useThreadContext } from "../page/threadPageContext";
import { recordedProblemError } from "./recordedProblems";
import { routeLabel } from "./routeLabels";

/** Entries that record what happened to the Thread rather than what was said in it. */

export function ThreadStartedBody({ payload }: { payload: ThreadStartedPayload }) {
  const { t } = useTranslation();
  const { nameOf } = useThreadContext();
  return (
    <>
      {t("threads.events.started", { title: payload.title, host: nameOf(payload.host) })}
      {payload.workflow === null ? ` ${t("threads.events.free")}` : ` ${t("threads.events.withWorkflow", { workflow: payload.workflow })}`}
      <BindingsLine bindings={payload.bindings} />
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
        <Link className="app-link font-mono" to={appPaths.thread(parent.threadId, parent.number)}>
          {payload.parent}
        </Link>
      )}
      {payload.offer_entry === null ? null : ` ${t("threads.events.fromOffer", { entry: payload.offer_entry })}`}
      {payload.continue_with_step === null ? null : ` ${t("threads.events.continuesWith", { step: payload.continue_with_step })}`}
    </>
  );
}

export function SettingsChangedBody({ payload }: { payload: SettingsChangedPayload }) {
  const { t } = useTranslation();
  const route = payload.settings.route;
  return (
    <>
      {t("threads.events.settingsChanged", {
        policy: t(`threads.answering.policies.${payload.settings.answering_policy}`),
        route: route === null ? t("threads.events.noRoute") : routeLabel(route, t),
        profile: payload.settings.permission_profile,
      })}
      <BindingsLine bindings={payload.bindings} />
    </>
  );
}

export function WorkflowEventBody({ payload }: { payload: WorkflowEventPayload }) {
  const { t } = useTranslation();
  return <>{t(`threads.events.workflow.${payload.event}`, { step: payload.step_key ?? "", workflow: payload.workflow ?? "" })}</>;
}

export function HostChangedBody({ payload }: { payload: HostChangedPayload }) {
  const { t } = useTranslation();
  const { nameOf } = useThreadContext();
  return <>{t("threads.events.hostChanged", { from: nameOf(payload.from_user), to: nameOf(payload.to_user) })}</>;
}

export function HostingChangedBody({ payload }: { payload: HostingChangedPayload }) {
  const { t } = useTranslation();
  return (
    <>
      {t(`threads.events.hosting.${payload.change}`)} · {t(`threads.events.hostingReasons.${payload.reason}`)}
    </>
  );
}

export function ProblemBody({ payload }: { payload: ProblemPayload }) {
  const { t } = useTranslation();
  const concern = payload.concerns.step_key ?? payload.concerns.candidate;
  return (
    <div className="space-y-1">
      {concern === null ? null : <p className="app-text-muted text-xs">{t("threads.events.problemConcerns", { concern })}</p>}
      <ErrorNotice error={recordedProblemError(payload.problem)} />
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
      const fork = await acceptForkOffer(entry.thread_id, entry.number, t("threads.fork.defaultTitle", { title: overview.title, entry: payload.at_entry }), clientRequestId);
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

function BindingsLine({ bindings }: { bindings: { content_version: string; corpus_version: string | null; subject: string | null } }) {
  const { t } = useTranslation();
  return (
    <span className="mt-0.5 block break-all font-mono text-[10px]">
      {t("threads.events.bindings", {
        content: bindings.content_version,
        corpus: bindings.corpus_version ?? "–",
        subject: bindings.subject ?? "–",
      })}
    </span>
  );
}
