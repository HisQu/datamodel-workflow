import { enumMembers, type ApiSchema } from "../apiSchema";
import { browserApiUrl } from "../http/apiConfiguration";
import { jsonBody, requestJson, withQuery } from "../http/httpClient";
import { readBoolean, readInteger, readNullableString, readObject, readOneOf, readString } from "../http/jsonDecoding";

/** The project's own Git as one Git bundle, for anyone who may read its repositories (F6, ADR-0042). */
export function projectCheckpointUrl(projectId: string): string {
  return browserApiUrl(`/projects/${encodeURIComponent(projectId)}/checkpoint`);
}

/**
 * Imports through DMW's Git host (`docs/components/content.md` D-18): Cloud creates the
 * hosted source, its mirror and its corpus connection in one call; Local uploads files as
 * the next commit of the corpus's upload source. Either way the connection's update
 * Workflow imports the commit in a Thread.
 */
export type UpdatePolicy = "automatic" | "on_demand";

export interface ImportedSource {
  readonly sourceId: string;
  readonly sourceName: string;
  readonly connectionId: string;
}

export interface CloudImportInput {
  readonly remote: string;
  readonly corpusId: string;
  readonly policy: UpdatePolicy;
  readonly branch: string;
  /** `null`: fetched only when someone asks. */
  readonly intervalSeconds: number | null;
  readonly workflow: string;
  /** The person's external connection a private repository is read through (ADR-0035);
   * `null` for a public one. Importing with it is their consent to copy the repository
   * for the project's members. */
  readonly externalConnectionId: string | null;
}

export interface SourceUpload extends ImportedSource {
  readonly createdSource: boolean;
  /** The upload's commit; `null` when the source held these files already. */
  readonly commit: string | null;
  /** With no new commit, how the import of these files stands; `up_to_date` only once the corpus holds them. */
  readonly importState: ConnectionState | null;
  readonly fileCount: number;
  /** The Run that imports these files, started before the answer (M2-2); `null` if it could not start now. */
  readonly threadId: string | null;
  /** Why that Run can never start by itself; `null` otherwise, when the server starts it at its next round. */
  readonly runFailure: UpdateFailure | null;
  /** The commit whose import the upload asked for; a Run that starts later is this commit's. */
  readonly importCommit: string | null;
}

/** Why a source update's Run can never start by itself, so a person asks for it again. */
export type UpdateFailure = ApiSchema<"UpdateFailure">;
export const UPDATE_FAILURES = enumMembers<UpdateFailure>({
  workflow_unavailable: true,
  corpus_missing: true,
  source_commit_missing: true,
  host_may_not_release: true,
});

/** A connection's state as the server serves it: its update, or while none is pending or runs, its source's fetch. */
export type ConnectionState = ApiSchema<"ConnectionState">;
export const CONNECTION_STATES = enumMembers<ConnectionState>({
  up_to_date: true,
  update_available: true,
  update_pending: true,
  update_running: true,
  update_failed: true,
  fetching: true,
  fetch_failed: true,
});

const TAR_MEDIA_TYPE = "application/x-tar";

function readImportedSource(value: unknown): ImportedSource {
  const body = readObject(value, "imported source");
  const source = readObject(body["source"], "source");
  return {
    sourceId: readString(source, "repository_id"),
    sourceName: readString(source, "name"),
    connectionId: readString(body, "connection_id"),
  };
}

export function importFromCloud(projectId: string, input: CloudImportInput): Promise<ImportedSource> {
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/source-imports`,
    body: jsonBody({
      remote: input.remote,
      corpus_id: input.corpusId,
      policy: input.policy,
      branch: input.branch,
      interval_seconds: input.intervalSeconds,
      workflow: input.workflow,
      external_connection_id: input.externalConnectionId,
    }),
    decodeResponse: readImportedSource,
  });
}

/** The import Workflow every upload into the corpus runs, pinned by its first upload; `null` before one. */
export function readUploadWorkflow(corpusId: string, signal?: AbortSignal): Promise<string | null> {
  return requestJson({
    method: "GET",
    path: `/corpora/${encodeURIComponent(corpusId)}/source-imports`,
    signal,
    decodeResponse: (value) => (value === null ? null : readString(readObject(value, "upload source"), "workflow")),
  });
}

/** `workflow` is needed only when this upload creates the corpus's upload source. */
export function uploadDocuments(corpusId: string, archive: Blob, workflow: string | null): Promise<SourceUpload> {
  return requestJson({
    method: "POST",
    path: withQuery(`/corpora/${encodeURIComponent(corpusId)}/source-imports`, { workflow }),
    body: { kind: "file", content: archive, contentType: TAR_MEDIA_TYPE },
    decodeResponse: (value) => {
      const body = readObject(value, "upload");
      return {
        ...readImportedSource(body),
        createdSource: readBoolean(body, "created_source"),
        commit: readNullableString(body, "commit"),
        importState: body["import_state"] == null ? null : readOneOf(body, "import_state", CONNECTION_STATES),
        fileCount: readInteger(body, "file_count"),
        threadId: readNullableString(body, "thread_id"),
        runFailure: body["run_failure"] == null ? null : readOneOf(body, "run_failure", UPDATE_FAILURES),
        importCommit: readNullableString(body, "import_commit"),
      };
    },
  });
}
