import { createChangeSignal } from "../../../shared/state/changeSignal";

/**
 * "The project's releases changed here": a release was made or published, or the project's
 * ResearchSpace setting changed, so the Releases tab and the settings' Export section read them again.
 */
const releases = createChangeSignal();

export const notifyReleasesChanged = releases.notify;
export const onReleasesChanged = releases.subscribe;
