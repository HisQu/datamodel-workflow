import type { TFunction } from "i18next";
import type { ProjectedHumanStep, RequestAudience } from "../../../api/threads/liveMessages";
import { decisionReason, needText, refusalText } from "../../../ui/feedback/refusalWords";
import { asDecision, type ActionDecision, type ViewerRefusal } from "../page/viewerActions";
import type { ThreadDisplayStatus } from "./threadStatus";

/**
 * Whom the waiting person step waits for (W-22 slice 1): module C names the request's audience, the web only words it.
 * For a viewer who can't answer, why not comes first where that is the reason (a closed Run, no permission to write).
 * `hostName` is `null` when the viewer hosts the Run.
 */
export function requestWaitText(
  step: ProjectedHumanStep,
  refusal: ViewerRefusal | null,
  hostName: string | null,
  t: TFunction,
): string {
  if (refusal === "closed" || refusal === "missing_permission") return refusalText(t, refusal);
  if (step.audience === "host")
    return hostName === null ? t("threads.waits.yours") : t("threads.waits.host", { name: hostName });
  return t(WAITS_FOR[step.audience]);
}

/**
 * Why nobody answers the step where it waits: the Run runs on its host's PC, and the host lacks what its Workflow needs
 * (module C's `host_lacks_permission`, with the host's remedy), named as far as module A names it.
 */
export function hostLacksReason(answering: ActionDecision, hostName: string, t: TFunction): string {
  const needs = answering.remedy?.needs;
  return needs === undefined
    ? refusalText(t, "host_lacks_permission")
    : t("threads.waits.hostLacks", { name: hostName, permission: needText(t, needs) });
}

/**
 * Why nobody answers the step there, and who can go on: the viewer, by forking it, where they are offered that fork
 * (`mayFork`); otherwise whoever holds what it needs (the orchestrator's walk on d0763d1ea, fault 1: a reader was told
 * to fork).
 */
export function hostLacksText(answering: ActionDecision, hostName: string, mayFork: boolean, t: TFunction): string {
  const needs = answering.remedy?.needs;
  const next = mayFork
    ? t("threads.waits.forkYourself")
    : needs === undefined
      ? t("threads.waits.othersForkUnnamed")
      : t("threads.waits.othersFork", { permission: needText(t, needs) });
  return `${hostLacksReason(answering, hostName, t)} ${next}`;
}

/**
 * Why the waiting step can't be answered where it waits, for this viewer (the orchestrator's walk on 710adf694): to the
 * host, their own missing permission, which their step shows; to others, the host's. `null` where it can, and the badge
 * says whom it waits for. `hostName` is `null` when the viewer hosts the Run; `mayFork`: the viewer is offered its fork.
 */
export function blockedWaitText(
  answering: ActionDecision,
  projectId: string,
  hostName: string | null,
  mayFork: boolean,
  t: TFunction,
): string | null {
  if (hostName === null)
    return answering.refusal === "missing_permission" ? decisionReason(t, asDecision(answering, projectId)) : null;
  return answering.refusal === "host_lacks_permission" ? hostLacksText(answering, hostName, mayFork, t) : null;
}

/**
 * The badge's words where the turn is another person's, on a Run someone else hosts: "Waiting for Hanna". A request its
 * writers answer (a saved Run's, its host alone; a live Run's) waits on the host who runs it (Johannes, 4 Nov 07:42), and
 * so does a Workflow waiting for a person to go on (accepted 09:43). `null` otherwise, and the badge keeps its status:
 * the viewer's own Run, or a review its curators or the memory's owner decide, the viewer perhaps among them.
 */
export function hostTurnText(
  status: ThreadDisplayStatus,
  step: ProjectedHumanStep | null,
  hostName: string | null,
  t: TFunction,
): string | null {
  if (hostName === null) return null;
  const hostsTurn = status === "ready" || (status === "input" && step !== null && HOSTS_TURN[step.audience]);
  return hostsTurn ? t("threads.waits.hostTurn", { name: hostName }) : null;
}

/**
 * Whether the badge names the host for each audience module C sends: yes where the Run's writers answer, no where an
 * owner decides. Every audience is worded here, so a new one fails the typecheck until it is.
 */
const HOSTS_TURN: Readonly<Record<RequestAudience, boolean>> = {
  host: true,
  participants: true,
  change_set_curators: false,
  result_curators: false,
  memory_owner: false,
};

/** The open request after the Run left its Workflow: module C keeps it open (W22-D2, PRV-064), and no step shows it until the host resumes the Workflow. */
export function workflowLeftText(hostName: string | null, t: TFunction): string {
  return hostName === null ? t("threads.waits.workflowLeftHost") : t("threads.waits.workflowLeft", { name: hostName });
}

const WAITS_FOR: Readonly<Record<Exclude<RequestAudience, "host">, string>> = {
  participants: "threads.waits.participants",
  change_set_curators: "threads.waits.changeSetCurators",
  result_curators: "threads.waits.resultCurators",
  memory_owner: "threads.waits.memoryOwner",
};
