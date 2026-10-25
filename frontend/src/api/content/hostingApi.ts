import { UiErrorException, isProblemWithCode } from "../../errors/uiError";
import { jsonBody, requestJson, requestWithoutContent } from "../http/httpClient";
import { readArray, readBoolean, readNullableString, readObject, readOneOf, readString } from "../http/jsonDecoding";

/** Existing Git-host routes: workspace, hosted sources, mirrors, mounts and connections. */
export type UpdatePolicy = "automatic" | "on_demand";
export interface HostedSource { readonly id: string; readonly name: string }
export interface Workspace {
  readonly id: string;
  readonly mounts: readonly { readonly sourceId: string; readonly name: string; readonly policy: UpdatePolicy; readonly pinned: string | null; readonly updateAvailable: boolean; readonly selection: readonly string[] }[];
}
const project = (id: string) => `/projects/${encodeURIComponent(id)}` as const;
const source = (id: string) => `/sources/${encodeURIComponent(id)}` as const;

function readRepository(value: unknown): HostedSource {
  const body = readObject(value, "repository");
  return { id: readString(body, "repository_id"), name: readString(body, "name") };
}
function readWorkspace(value: unknown): Workspace {
  const body = readObject(value, "workspace");
  return { id: readRepository(body["repository"]).id, mounts: readArray(body["mounts"], "mounts", (value) => {
    const mount = readObject(value, "mount");
    return { sourceId: readString(mount, "source_id"), name: readString(mount, "name"), policy: readOneOf(mount, "policy", ["automatic", "on_demand"]), pinned: readNullableString(mount, "pinned"), updateAvailable: readBoolean(mount, "update_available"), selection: readArray(mount["selection"], "selection", (value) => readString({ value }, "value")) };
  }) };
}
export function listHostedSources(projectId: string, signal?: AbortSignal): Promise<HostedSource[]> {
  return requestJson({ method: "GET", path: `${project(projectId)}/sources`, signal, decodeResponse: (body) => readArray(body, "sources", readRepository) });
}
export async function readProjectWorkspace(projectId: string, signal?: AbortSignal): Promise<Workspace | null> {
  try {
    return await requestJson({ method: "GET", path: `${project(projectId)}/workspace`, signal, decodeResponse: readWorkspace });
  } catch (error) {
    if (error instanceof UiErrorException && isProblemWithCode(error.uiError, "resource_not_found") && error.uiError.kind === "problem" && error.uiError.problem.details["resource_kind"] === "workspace") return null;
    throw error;
  }
}
export function createProjectWorkspace(projectId: string): Promise<Workspace> {
  return requestJson({ method: "PUT", path: `${project(projectId)}/workspace`, decodeResponse: readWorkspace });
}
export function createHostedSource(projectId: string, name: string): Promise<HostedSource> {
  return requestJson({ method: "POST", path: `${project(projectId)}/sources`, body: jsonBody({ name }), decodeResponse: readRepository });
}
export function configureSourceMirror(sourceId: string, remote: string, branch: string, intervalSeconds: number | null): Promise<void> {
  return requestWithoutContent({ method: "PUT", path: `${source(sourceId)}/mirror`, body: jsonBody({ remote, branches: [branch], interval_seconds: intervalSeconds }) });
}
export function fetchSourceMirror(sourceId: string): Promise<"fetched" | "unchanged"> {
  return requestJson({ method: "POST", path: `${source(sourceId)}/mirror/fetch`, decodeResponse: (body) => readOneOf(readObject(body, "mirror fetch"), "status", ["fetched", "unchanged"]) });
}
export function mountHostedSource(workspaceId: string, input: { readonly sourceId: string; readonly name: string; readonly policy: UpdatePolicy; readonly selection: readonly string[] }): Promise<Workspace> {
  return requestJson({ method: "POST", path: `/workspaces/${encodeURIComponent(workspaceId)}/mounts`, body: jsonBody({ source_id: input.sourceId, name: input.name, policy: input.policy, selection: input.selection }), decodeResponse: readWorkspace });
}
export function createSourceConnection(sourceId: string, input: { readonly corpusId: string; readonly branch: string; readonly policy: UpdatePolicy; readonly workflow: string }): Promise<void> {
  return requestJson({ method: "POST", path: `${source(sourceId)}/connections`, body: jsonBody({ corpus_id: input.corpusId, branch: input.branch, policy: input.policy, workflow: input.workflow }), decodeResponse: (body) => { readString(readObject(body, "connection"), "connection_id"); } });
}
