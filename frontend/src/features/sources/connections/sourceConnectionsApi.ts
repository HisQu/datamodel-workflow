import { isAbortError, requestJson } from "../../../api/http/httpClient";
import { isProblemWithCode, reportUiError, toUiError } from "../../../errors/uiError";
import { readArray, readNullableString, readObject, readOneOf, readString } from "../../../api/http/jsonDecoding";
import { readThread } from "../../../api/threads/threadsApi";
import { listProjectPeople } from "../../../api/access/accessApi";
import { readStringList } from "../../../api/content/contentDecoders";
import {
  CONNECTION_STATES,
  UPDATE_FAILURES,
  type ConnectionState,
  type UpdateFailure,
} from "../../../api/content/hostingApi";
import { enumMembers, type ApiSchema } from "../../../api/apiSchema";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { latestUpdateRequest, type UpdateThread } from "./connectionState";

export interface SourceConnection {
  readonly connectionId: string;
  readonly sourceId: string;
  readonly sourceName: string;
  /** The upstream the source mirrors; `null` for uploads and pushes to DMW. */
  readonly sourceRemote: string | null;
  readonly corpusId: string;
  readonly branch: string;
  readonly host: string;
  readonly hostName?: string;
  readonly policy: "automatic" | "on_demand";
  readonly upstream: string | null;
  readonly upstreamAt: string | null;
  readonly imported: string | null;
  readonly importedAt: string | null;
  readonly importedSelection?: readonly string[] | null;
  /** A commit with no request that waits for "Update now": an on-demand head, or one whose update Run was removed. */
  readonly available?: string | null;
  readonly requests: readonly {
    readonly newCommit: string;
    readonly state: "pending" | "started" | "proposed" | "failed";
    readonly thread: string | null;
    /** Why a failed request can't go on by itself. */
    readonly failure?: UpdateFailure | null;
  }[];
  /** The server's state of the connection; its update's details come from the request and its Thread. */
  readonly state: ConnectionState;
  /** Why the source's last fetch failed, while `state` is `fetch_failed`. */
  readonly fetchFailure?: FetchFailure | null;
}

export type FetchFailure = ApiSchema<"FetchFailure">;
export const FETCH_FAILURES = enumMembers<FetchFailure>({
  deadline: true,
  stalled: true,
  unreachable: true,
  not_found: true,
  access_withdrawn: true,
  not_configured: true,
  history_rewritten: true,
  storage_low: true,
  other: true,
});

export interface ConnectionStatusView {
  readonly connection: SourceConnection;
  readonly thread: UpdateThread | null;
  /** What reading the newest request's Run came to; absent where it started none. */
  readonly runCheck?: RunCheck;
}

/** What reading an import's Run came to: the person reads it, they can't or it is gone, or no answer came. */
export type RunCheck = "readable" | "unavailable" | "failed";

function connectionPath(sourceId: string) {
  return `/sources/${encodeURIComponent(sourceId)}/connections` as const;
}

/** Every connection of the project, or only those of `onlySource`, so that no other source's failure hides them. */
export async function listSourceConnections(
  projectId: string,
  signal: AbortSignal,
  onlySource: string | null = null,
): Promise<readonly ConnectionStatusView[]> {
  const [all, members] = await Promise.all([
    requestJson({
      method: "GET",
      path: `/projects/${encodeURIComponent(projectId)}/sources`,
      signal,
      decodeResponse: (body) =>
        readArray(body, "sources", (value) => {
          const source = readObject(value, "source");
          return {
            id: readString(source, "repository_id"),
            name: readString(source, "name"),
            remote: readNullableString(source, "upstream_remote"),
          };
        }),
    }),
    listProjectPeople(projectId, signal),
  ]);
  const sources = all.filter(({ id }) => onlySource === null || id === onlySource);
  const lists = await Promise.all(
    sources.map(async (source) => {
      const connections = await requestJson({
        method: "GET",
        path: connectionPath(source.id),
        signal,
        decodeResponse: (body) =>
          readArray(body, "source connections", (value): SourceConnection => {
            const item = readObject(value, "connection");
            return {
              connectionId: readString(item, "connection_id"),
              sourceId: source.id,
              sourceName: source.name,
              sourceRemote: source.remote,
              corpusId: readString(item, "corpus_id"),
              branch: readString(item, "branch"),
              host: readString(item, "host"),
              hostName:
                members.find((member) => member.userId === readString(item, "host"))?.displayName ??
                readString(item, "host"),
              policy: readOneOf(item, "policy", ["automatic", "on_demand"]),
              upstream: readNullableString(item, "upstream"),
              upstreamAt: readNullableString(item, "upstream_at"),
              imported: readNullableString(item, "imported"),
              importedAt: readNullableString(item, "imported_at"),
              importedSelection: item["imported_selection"] == null ? null : readStringList(item, "imported_selection"),
              available: readNullableString(item, "available"),
              state: readOneOf(item, "state", CONNECTION_STATES),
              fetchFailure: item["fetch_failure"] == null ? null : readOneOf(item, "fetch_failure", FETCH_FAILURES),
              requests: readArray(item["requests"], "update requests", (value) => {
                const request = readObject(value, "update request");
                return {
                  newCommit: readString(request, "new_commit"),
                  thread: readNullableString(request, "thread"),
                  state: readOneOf(request, "state", ["pending", "started", "proposed", "failed"]),
                  failure: request["failure"] == null ? null : readOneOf(request, "failure", UPDATE_FAILURES),
                };
              }),
            };
          }),
      });
      return Promise.all(
        connections.map(async (connection): Promise<ConnectionStatusView> => {
          const request = latestUpdateRequest(connection);
          if (request?.state !== "started" || request.thread === null) return { connection, thread: null };
          const { thread, check } = await readUpdateRun(request.thread, signal);
          return { connection, thread, runCheck: check };
        }),
      );
    }),
  );
  return lists.flat();
}

/**
 * An import's Run as its receipt and its connection show it. A Run that can't be read never fails what stands around
 * it, which has its own recorded state; only a read called off is thrown.
 */
export async function readUpdateRun(
  threadId: string,
  signal: AbortSignal,
): Promise<{ readonly threadId: string; readonly thread: UpdateThread | null; readonly check: RunCheck }> {
  try {
    return { threadId, thread: updateThreadOf(await readThread(threadId, signal)), check: "readable" };
  } catch (caught: unknown) {
    if (isAbortError(caught)) throw caught;
    const error = toUiError(caught);
    reportUiError(error);
    // A Run whose start is still being written is "not found" too, marked `starting`: that says nothing of the person.
    const isStarting = error.kind === "problem" && error.problem.details["starting"] === true;
    const isRefused = isProblemWithCode(error, "resource_not_found") && !isStarting;
    return { threadId, thread: null, check: isRefused ? "unavailable" : "failed" };
  }
}

/** The update Thread's status from its overview: the server's step progress, not only whether it is live. */
function updateThreadOf(overview: ThreadOverview): UpdateThread {
  return {
    status: overview.projection.display_status,
    threadState: overview.state,
    connectorOnline: overview.connectorOnline,
  };
}

/** Ask the connection to import its newest commit now: the update of an `on_demand` connection, a first import, or a failed update again. */
export async function requestSourceUpdate(
  connection: Pick<SourceConnection, "sourceId" | "connectionId">,
): Promise<void> {
  await requestJson({
    method: "POST",
    path: `${connectionPath(connection.sourceId)}/${encodeURIComponent(connection.connectionId)}/update`,
    decodeResponse: (body) => {
      readObject(body, "requested source update");
    },
  });
}
