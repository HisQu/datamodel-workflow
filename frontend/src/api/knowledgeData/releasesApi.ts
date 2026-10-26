import { jsonBody, requestJson } from "../http/httpClient";
import { items, project, version } from "./knowledgeDataApi";
import type { DatasetMetadata } from "./knowledgeDataDecoders";
import {
  readPublication,
  readReleaseSummary,
  readResearchSpaceProject,
  readResearchSpaceStatus,
  type Publication,
  type ReleaseSummary,
  type ResearchSpaceProject,
  type ResearchSpaceStatus,
} from "./releaseDecoders";

/**
 * Releasing from the Ontology page and publishing to the installation's one ResearchSpace
 * (`docs/components/knowledge-data.md` K-12, K-13).
 */

export interface ReleaseRequest {
  readonly metadata: DatasetMetadata;
  readonly members: readonly string[];
  /** A merged model version's commit; `null`: the newest. */
  readonly modelVersion: string | null;
  /** The project's newest release number; 0 before its first release. */
  readonly expectedLatestVersion: number;
}

/** The project's releases, newest first, each with its newest ResearchSpace publication. */
export function listReleases(projectId: string, signal?: AbortSignal): Promise<ReleaseSummary[]> {
  return requestJson({ method: "GET", path: `${project(projectId)}/releases`, signal, decodeResponse: items(readReleaseSummary) });
}

/** The first release creates the project's dataset; later ones are its next versions. */
export function createRelease(projectId: string, request: ReleaseRequest): Promise<ReleaseSummary> {
  const { metadata } = request;
  return requestJson({
    method: "POST",
    path: `${project(projectId)}/releases`,
    body: jsonBody({
      metadata: { title: metadata.title, description: metadata.description, licence: metadata.licence, keywords: metadata.keywords },
      members: request.members,
      model_version: request.modelVersion,
      expected_latest_version: request.expectedLatestVersion,
    }),
    decodeResponse: readReleaseSummary,
  });
}

export function getResearchSpaceStatus(signal?: AbortSignal): Promise<ResearchSpaceStatus> {
  return requestJson({ method: "GET", path: "/knowledge-data/researchspace", signal, decodeResponse: readResearchSpaceStatus });
}

export function getResearchSpaceProject(projectId: string, signal?: AbortSignal): Promise<ResearchSpaceProject> {
  return requestJson({
    method: "GET",
    path: `${project(projectId)}/knowledge-data/researchspace`,
    signal,
    decodeResponse: readResearchSpaceProject,
  });
}

/** Project administrators only. */
export function setResearchSpacePublishing(projectId: string, publishes: boolean): Promise<ResearchSpaceProject> {
  return requestJson({
    method: "PUT",
    path: `${project(projectId)}/knowledge-data/researchspace`,
    body: jsonBody({ publishes }),
    decodeResponse: readResearchSpaceProject,
  });
}

/** Export, regenerate the project's pages and make ResearchSpace use them; the record says how far it came. */
export function publishToResearchSpace(datasetId: string, number: number): Promise<Publication> {
  return requestJson({ method: "POST", path: `${version(datasetId, number)}/researchspace`, decodeResponse: readPublication });
}
