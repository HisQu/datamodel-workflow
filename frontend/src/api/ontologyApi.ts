import { rejectUntilAvailable } from "../errors/uiError";
import type { OntologyViewerModel } from "../features/ontology/viewer/types";

/**
 * The project ontology at a version (FR-MODEL-1), for the ontology browser.
 *
 * Arrives in milestone M2 with the content repository. Until then every operation rejects
 * with `featureUnavailable`. M2 maps the server's contract onto `OntologyViewerModel`,
 * which the existing viewer renders unchanged.
 */

export interface OntologyVersionSummary {
  /** The version as it appears in links, for example a Git commit ID. */
  readonly version: string;
  /** What the user sees, for example `1.4.0`. */
  readonly label: string;
}

export interface OntologyAtVersion {
  readonly version: string;
  readonly model: OntologyViewerModel;
  /** The ontology as Turtle, for the raw view. */
  readonly turtle: string;
}

/** Ontology versions, newest first. */
export function listOntologyVersions(
  _signal?: AbortSignal,
): Promise<readonly OntologyVersionSummary[]> {
  return rejectUntilAvailable("ontology");
}

export function readOntologyAtVersion(
  _version: string,
  _signal?: AbortSignal,
): Promise<OntologyAtVersion> {
  return rejectUntilAvailable("ontology");
}
