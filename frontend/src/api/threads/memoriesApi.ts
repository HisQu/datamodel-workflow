import { enumMembers } from "../apiSchema";
import { jsonBody, requestJson, requestWithoutContent, withQuery } from "../http/httpClient";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
} from "../http/jsonDecoding";

/**
 * Memories (`docs/components/memory.md`): a title, an optional note and the exact Thread
 * passages they rest on, kept by people or saved by agents. Routes:
 * `server/src/dmw/api/routes/threads/memories.py`. Built provisionally, awaiting acceptance.
 */

export type MemoryState = "proposed" | "active" | "stale" | "retired" | "discarded";
export type MemoryScope = "project" | "personal";
export type AgentMemoryPolicy = "keep" | "confirm" | "off";
/** What a person does to a memory by hand. */
export type MemoryAction = "confirm" | "discard" | "keep" | "retire" | "restore";

export const MEMORY_STATES = enumMembers<MemoryState>({ proposed: true, active: true, stale: true, retired: true, discarded: true });
export const MEMORY_SCOPES = enumMembers<MemoryScope>({ project: true, personal: true });
export const AGENT_MEMORY_POLICIES = enumMembers<AgentMemoryPolicy>({ keep: true, confirm: true, off: true });
const ORIGIN_KINDS = ["person", "agent"] as const;

export interface MemorySource {
  readonly entry: string;
  readonly threadTitle: string;
  /** The passage, verbatim, read from its entry. */
  readonly text: string;
}

export interface Memory {
  readonly memoryId: string;
  readonly scope: MemoryScope;
  readonly ownerUserId: string;
  readonly title: string;
  readonly note: string | null;
  readonly reason: string | null;
  readonly origin: (typeof ORIGIN_KINDS)[number];
  readonly state: MemoryState;
  readonly lastUsedAt: string | null;
  readonly useCount: number;
  readonly sources: readonly MemorySource[];
  /** The caller may keep, retire, restore and delete it. */
  readonly mayChange: boolean;
  /** It waits for confirmation and the caller may give it. */
  readonly mayConfirm: boolean;
}

export interface MemoryPolicy {
  readonly personal: AgentMemoryPolicy;
  readonly project: AgentMemoryPolicy;
  /** The caller administers the project. */
  readonly mayChange: boolean;
}

export interface CleanupReport {
  readonly flagged: number;
  readonly retired: number;
  readonly expired: number;
  readonly purged: number;
}

function decodeSource(value: unknown): MemorySource {
  const object = readObject(value, "memory source");
  return { entry: readString(object, "entry"), threadTitle: readString(object, "thread_title"), text: readString(object, "text") };
}

export function decodeMemory(value: unknown): Memory {
  const object = readObject(value, "memory");
  return {
    memoryId: readString(object, "memory_id"),
    scope: readOneOf(object, "scope", MEMORY_SCOPES),
    ownerUserId: readString(object, "owner_user_id"),
    title: readString(object, "title"),
    note: readNullableString(object, "note"),
    reason: readNullableString(object, "reason"),
    origin: readOneOf(readObject(object["origin"], "memory origin"), "kind", ORIGIN_KINDS),
    state: readOneOf(object, "state", MEMORY_STATES),
    lastUsedAt: readNullableString(object, "last_used_at"),
    useCount: readInteger(object, "use_count"),
    sources: readArray(object["sources"], "memory sources", decodeSource),
    mayChange: readBoolean(object, "may_change"),
    mayConfirm: readBoolean(object, "may_confirm"),
  };
}

function decodePolicy(value: unknown): MemoryPolicy {
  const object = readObject(value, "memory policy");
  return {
    personal: readOneOf(object, "personal", AGENT_MEMORY_POLICIES),
    project: readOneOf(object, "project", AGENT_MEMORY_POLICIES),
    mayChange: readBoolean(object, "may_change"),
  };
}

function decodeReport(value: unknown): CleanupReport {
  const object = readObject(value, "cleanup report");
  return {
    flagged: readInteger(object, "flagged"),
    retired: readInteger(object, "retired"),
    expired: readInteger(object, "expired"),
    purged: readInteger(object, "purged"),
  };
}

const memoriesPath = (projectId: string, rest = ""): `/${string}` => `/projects/${encodeURIComponent(projectId)}/memories${rest}`;
const policyPath = (projectId: string): `/${string}` => `/projects/${encodeURIComponent(projectId)}/memory-policy`;

export function listMemories(projectId: string, state: MemoryState, scope: MemoryScope | null, signal?: AbortSignal): Promise<readonly Memory[]> {
  return requestJson({
    method: "GET",
    path: withQuery(memoriesPath(projectId), { state, scope }),
    signal,
    decodeResponse: (body) => readArray(body, "memories", decodeMemory),
  });
}

/** One passage a person keeps: the exact text of an entry, and which appearance of it. */
export interface MemorySourceDraft {
  /** `<thread id>#<entry number>`. */
  readonly entry: string;
  readonly quote: string;
  readonly occurrence: number;
}

export interface MemoryDraft {
  readonly scope: MemoryScope;
  readonly title: string;
  readonly note: string | null;
  readonly sources: readonly MemorySourceDraft[];
}

/** Keep a memory (memory.md MEM-2): active at once. */
export function keepMemory(projectId: string, draft: MemoryDraft): Promise<Memory> {
  return requestJson({ method: "POST", path: memoriesPath(projectId), body: jsonBody(draft), decodeResponse: decodeMemory });
}

export function changeMemory(projectId: string, memoryId: string, action: MemoryAction): Promise<Memory> {
  return requestJson({ method: "POST", path: memoriesPath(projectId, `/${encodeURIComponent(memoryId)}/${action}`), decodeResponse: decodeMemory });
}

export function deleteMemory(projectId: string, memoryId: string): Promise<void> {
  return requestWithoutContent({ method: "DELETE", path: memoriesPath(projectId, `/${encodeURIComponent(memoryId)}`) });
}

export function readMemoryPolicy(projectId: string, signal?: AbortSignal): Promise<MemoryPolicy> {
  return requestJson({ method: "GET", path: policyPath(projectId), signal, decodeResponse: decodePolicy });
}

export function setMemoryPolicy(projectId: string, personal: AgentMemoryPolicy, project: AgentMemoryPolicy): Promise<MemoryPolicy> {
  return requestJson({ method: "PUT", path: policyPath(projectId), body: jsonBody({ personal, project }), decodeResponse: decodePolicy });
}

export function runMemoryCleanup(projectId: string): Promise<CleanupReport> {
  return requestJson({ method: "POST", path: memoriesPath(projectId, "/cleanup"), decodeResponse: decodeReport });
}
