/**
 * Runs: the Runs list, the Run view, starting and steering work. Code outside the folder
 * imports only what is exported here (DR-A-08).
 */
export { default as ThreadsSidebar } from "./list/ThreadsSidebar";
export { default as NewThreadButton } from "./list/NewThreadButton";
/** For the top bar's counts on the Runs tab: the host offers made to the person, and what waits for them outside the
 * Runs they settled. */
export { openHostOffers, useHostOfferInbox } from "./hosting/incomingHostOffers";
export { default as RunsWaitingBadge } from "./list/RunsWaitingBadge";
/** The state mark on a Run's tab. */
export { default as RunTabMark } from "./list/RunTabMark";
export { useRunTabMarks } from "./list/useRunTabMarks";
/** Whether a Run's page shows a change set's review, for the review's own address (ADR-0031 D4). */
export { runShowsReview } from "./page/reviewInRun";
export { RunMarginsContext, useRunMargins, type RunMargins } from "./page/runMargins";
export { readPreparationAddress } from "./prepare/intentAddress";
/** Starting work on an item (WA-11): how a form hands its draft or its item to the agent. */
export {
  askFromForm,
  editIntent,
  useHerePath,
  useNewThread,
  useShippedWorkflow,
  useThreadPreparation,
} from "./prepare";
export { useProjectThreads } from "./data/useProjectThreads";
/** A Workflow's way to its Runs (#192), for its page. */
export { default as WorkflowRunsLink } from "./list/WorkflowRunsLink";
/** The window's live socket and its context, for a host that gives its own (a test's); the app's is `ThreadLiveProvider`. */
export { ThreadLiveClient } from "./live/threadLiveClient";
export { ThreadLiveContext } from "./live/threadLiveContext";
/** A recorded problem (a Run's, a batch item's, a rebuild's) as the one error type `ErrorNotice` shows (NFR-5). */
export { recordedProblemError } from "./entries/recordedProblems";
/** A Run's recorded problem as its log shows it, for a batch item that ran as that Run. */
export { default as RecordedProblemNotice } from "./entries/RecordedProblemNotice";
