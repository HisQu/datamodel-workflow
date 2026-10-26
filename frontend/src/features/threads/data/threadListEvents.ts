import { createChangeSignal } from "../../../shared/state/changeSignal";

/**
 * "The list of Threads changed here": a Thread was started, forked or closed in this tab,
 * so the list is read again while the live socket's project feed is not current
 * (`useProjectThreads`); while it is, the feed brings the change.
 */
const threadList = createChangeSignal();

export const notifyThreadListChanged = threadList.notify;
export const onThreadListChanged = threadList.subscribe;
