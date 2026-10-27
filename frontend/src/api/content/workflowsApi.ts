import { requestJson, withQuery } from "../http/httpClient";
import { readArray, readBoolean, readInteger, readObject, readString } from "../http/jsonDecoding";
import { readCollectionVersionSummary, type CollectionVersionSummary } from "./contentDecoders";

/**
 * The project's model versions and the Workflow library at each (module B,
 * `docs/components/workflows.md`). A Workflow is picked as one exact `VersionRef`, so a
 * Thread started from it always runs the same steps (FR-WF-2, FR-WF-6).
 */

/** A model version; its `reference` is a Thread's `content_version`. */
export type ContentVersion = CollectionVersionSummary;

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
  /** The project runs it: one of its own, or a library Workflow its bindings name; pickers offer these first. */
  readonly runsInProject: boolean;
}

/** The project's model versions, newest first. */
export function listContentVersions(projectId: string, signal?: AbortSignal): Promise<readonly ContentVersion[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/content/versions`,
    signal,
    decodeResponse: (body) => readArray(body, "model versions", (item) => readCollectionVersionSummary(item, "model version")),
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

/**
 * A project without content gains the installation's libraries for new projects, as a new
 * project does (F16, built provisionally); returns its first model version.
 */
export function gainNewProjectLibraries(projectId: string): Promise<string> {
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/content/new-project-libraries`,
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
            runsInProject: readBoolean(workflow, "runs_in_project"),
          };
        }),
      };
    },
  });
}
