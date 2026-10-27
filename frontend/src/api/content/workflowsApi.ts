import { enumMembers, type ApiSchema } from "../apiSchema";
import { requestJson, withQuery } from "../http/httpClient";
import { readArray, readBoolean, readInteger, readNullableString, readObject, readOneOf, readOptionalString, readString } from "../http/jsonDecoding";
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
  /** The job a shipped Workflow does, so the app finds it without its name or ID (ADR-0031 D3); `null` for any other. */
  readonly purpose: WorkflowPurpose | null;
}

export type WorkflowPurpose = ApiSchema<"WorkflowPurpose">;

const WORKFLOW_PURPOSES = enumMembers<WorkflowPurpose>({ edit_item: true, keep_memory: true, review_memories: true });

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
            purpose: workflow["purpose"] == null ? null : readOneOf(workflow, "purpose", WORKFLOW_PURPOSES),
          };
        }),
      };
    },
  });
}

/** Every step a project can use at one model version: its own and those of the libraries it pins (F36). */
export interface StepListing {
  /** The model version listed. */
  readonly version: string;
  readonly steps: readonly ListedStep[];
}

export interface ListedStep {
  /** `VersionRef` `<item id>@<version>`. */
  readonly reference: string;
  readonly name: string;
  readonly description: string;
  readonly stepKind: "agent" | "human" | "tool";
  /** The pinned library project the step comes from; `null` for the project's own. */
  readonly library: string | null;
  readonly inputs: readonly ListedStepInput[];
  readonly outputs: readonly ListedStepOutput[];
}

/** A kind of data a step takes or gives (ADR-0032): a value kind, a subject, a model or a scalar. */
export type DataKind = ApiSchema<"DataKind">;

/** Every data kind; the ones that are not value kinds have their words in `workflows.node.dataKinds`. */
export const DATA_KINDS = enumMembers<DataKind>({
  text: true,
  choice: true,
  annotations: true,
  instance_data: true,
  change_set: true,
  text_units: true,
  item: true,
  item_refs: true,
  term_cards: true,
  check_report: true,
  derived: true,
  workspace_file: true,
  corpus_import: true,
  source_version: true,
  document: true,
  segment: true,
  document_set: true,
  corpus: true,
  model: true,
  string: true,
  integer: true,
  number: true,
  boolean: true,
  enum: true,
});

/** One declared input slot (W-4) and what fills it by default. */
export interface ListedStepInput {
  readonly name: string;
  /** The kinds it accepts: a value of any of them. */
  readonly kinds: readonly DataKind[];
  readonly required: boolean;
  /** Its default value as JSON; `null` without one. */
  readonly defaultValue: unknown;
  readonly label: string;
  readonly description: string;
  readonly segmentType: string | null;
  readonly itemKind: string | null;
}

export interface ListedStepOutput {
  readonly name: string;
  readonly kind: DataKind;
}

const STEP_KINDS = ["agent", "human", "tool"] as const;

/**
 * The steps of one model version (its commit), or of the latest with `null`, optionally
 * only those whose name or description matches `query`.
 */
export function listSteps(projectId: string, commit: string | null, query: string | null, signal?: AbortSignal): Promise<StepListing> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/steps`, { version: commit, query }),
    signal,
    decodeResponse: decodeStepListing,
  });
}

export function decodeStepListing(body: unknown): StepListing {
  const listing = readObject(body, "step listing");
  return {
    version: readString(listing, "version"),
    steps: readArray(listing["steps"], "steps", (item) => {
      const step = readObject(item, "step");
      return {
        reference: readString(step, "reference"),
        name: readString(step, "name"),
        description: readString(step, "description"),
        stepKind: readOneOf(step, "step_kind", STEP_KINDS),
        library: readNullableString(step, "library"),
        inputs: readArray(step["inputs"], "step inputs", (value) => {
          const input = readObject(value, "step input");
          return {
            name: readString(input, "name"),
            kinds: readArray(input["kinds"], "accepted kinds", (kind) => readOneOf({ kind }, "kind", DATA_KINDS)),
            required: readBoolean(input, "required"),
            defaultValue: input["default"] ?? null,
            label: readString(input, "label"),
            description: readString(input, "description"),
            segmentType: readOptionalString(input, "segment_type") ?? null,
            itemKind: readOptionalString(input, "item_kind") ?? null,
          };
        }),
        outputs: readArray(step["outputs"], "step outputs", (value) => {
          const output = readObject(value, "step output");
          return { name: readString(output, "name"), kind: readOneOf(output, "kind", DATA_KINDS) };
        }),
      };
    }),
  };
}
