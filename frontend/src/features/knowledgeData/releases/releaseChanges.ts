import { createChangeSignal } from "../../../shared/state/changeSignal";

/**
 * "The project's releases changed here": a release was made or published, or the project's
 * ResearchSpace setting changed, so the Ontology sidebar's release list reads again.
 */
const releases = createChangeSignal();

export const notifyReleasesChanged = releases.notify;
export const onReleasesChanged = releases.subscribe;
