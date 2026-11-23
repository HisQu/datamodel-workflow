/**
 * Runs: the Runs list, the Run view, starting and steering work. Code outside the folder
 * imports only what is exported here (DR-A-08).
 */
export { default as ThreadsSidebar } from "./list/ThreadsSidebar";
export { default as NewThreadButton } from "./list/NewThreadButton";
export { RunMarginsContext, useRunMargins, type RunMargins } from "./page/runMargins";
export { readPreparationAddress } from "./prepare/intentAddress";
/** A document's presentation (Documents' Render): its start, and putting its Run on the person's own connector. */
export { startPresentation } from "./prepare/startCommands";
export { runOnOwnConnector } from "./hosting/automaticHosting";
export { onlineConnectors } from "./hosting/routeChoices";
export { useProjectThreads } from "./data/useProjectThreads";
export { useThreadOverview } from "./data/useThreadOverview";
export { useLiveThread } from "./live/threadLiveContext";
export { default as ThreadStatusBadge } from "./status/ThreadStatusBadge";
/** The window's live socket and its context, for a host that gives its own (a test's); the app's is `ThreadLiveProvider`. */
export { ThreadLiveClient } from "./live/threadLiveClient";
export { ThreadLiveContext } from "./live/threadLiveContext";
