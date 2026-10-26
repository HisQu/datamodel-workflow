import { requestJson, withQuery } from "../http/httpClient";
import { readArray, readBoolean, readInteger, readNullableString, readObject, readString } from "../http/jsonDecoding";

/**
 * The project's model versions and the Workflow library at each (module B,
 * `docs/components/workflows.md`). A Workflow is picked as one exact `VersionRef`, so a
 * Thread started from it always runs the same steps (FR-WF-2, FR-WF-6).
 */

export interface ContentVersion {
  /** `CollectionVersionRef` `<project content id>@<commit>`: a Thread's `content_version`. */
  readonly reference: string;
  readonly commit: string;
  readonly message: string;
  /** ISO 8601. */
  readonly committedAt: string;
  readonly author: string | null;
}

export interface WorkflowListing {
  /** The model version listed. */
  readonly version: string;
  readonly workflows: readonly WorkflowSummary[];
}

export interface WorkflowSummary {
  /** `VersionRef` `<item id>@<version>`. */
  readonly reference: string;
  readonly name: string;
  readonly description: string;
  readonly stepCount: number;
  /** A step reads the bound source version: the Workflow can update a corpus from a hosted source. */
  readonly readsSourceVersion: boolean;
}

/** The project's model versions, newest first. */
export function listContentVersions(projectId: string, signal?: AbortSignal): Promise<readonly ContentVersion[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/content/versions`,
    signal,
    decodeResponse: (body) =>
      readArray(body, "model versions", (item) => {
        const version = readObject(item, "model version");
        return {
          reference: readString(version, "reference"),
          commit: readString(version, "commit"),
          message: readString(version, "message"),
          committedAt: readString(version, "committed_at"),
          author: readNullableString(version, "author"),
        };
      }),
  });
}

/**
 * Opens the project's content if it has none yet, as its first, empty model version, and
 * returns the newest model version: what a free Thread in a new project binds (T-3).
 */
export function openProjectContent(projectId: string): Promise<string> {
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/content`,
    decodeResponse: (body) => readString(readObject(body, "project content"), "latest_version"),
  });
}

/** The Workflows of one model version (its commit), or of the latest with `null`. */
export function listWorkflows(projectId: string, commit: string | null, signal?: AbortSignal): Promise<WorkflowListing> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/workflows`, { version: commit }),
    signal,
    decodeResponse: (body) => {
      const listing = readObject(body, "Workflow listing");
      return {
        version: readString(listing, "version"),
        workflows: readArray(listing["workflows"], "Workflows", (item) => {
          const workflow = readObject(item, "Workflow");
          return {
            reference: readString(workflow, "reference"),
            name: readString(workflow, "name"),
            description: readString(workflow, "description"),
            stepCount: readInteger(workflow, "step_count"),
            readsSourceVersion: readBoolean(workflow, "reads_source_version"),
          };
        }),
      };
    },
  });
}
