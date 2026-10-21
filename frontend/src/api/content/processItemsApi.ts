import { enumMembers } from "../apiSchema";
import { requestJson, withQuery } from "../http/httpClient";
import {
  isJsonObject,
  readArray,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import type {
  ArtifactSummary,
  ItemTarget,
  NamedItem,
  OutputPartReference,
  SelectorRead,
  StepKind,
  StepSummary,
  WorkflowStepRole,
  WorkflowStepStart,
  WorkflowDefinition,
  WorkflowDefinitionStep,
} from "./processDefinitions";

/**
 * Reads process items for the Workflow view from `GET /content/items/{version ref}`
 * (module B). A Workflow, a step or an artifact becomes the summary the view draws
 * (`processDefinitions.ts`); every other kind is `other`. Both `dmw-workflow/1` and `/2`
 * and both `dmw-step/1` and `/2` are read: `/1` has no roles, sub-workflows, exports or
 * tool steps (processes.md P-1, P-13).
 */

export type ProcessItem =
  | { readonly kind: "workflow"; readonly workflow: WorkflowDefinition }
  | { readonly kind: "step"; readonly step: StepSummary }
  | { readonly kind: "artifact"; readonly artifact: ArtifactSummary }
  | { readonly kind: "other"; readonly item: NamedItem };

export const STEP_KINDS = enumMembers<StepKind>({ agent: true, human: true, tool: true });
const ROLES = enumMembers<WorkflowStepRole>({ main: true, input: true });
const STARTS = enumMembers<WorkflowStepStart>({ automatic: true, on_request: true });

export function readProcessItem(reference: string, signal?: AbortSignal): Promise<ProcessItem> {
  return requestJson({
    method: "GET",
    path: itemPath(reference),
    signal,
    decodeResponse: decodeProcessItem,
  });
}

/** An item as the project's listing names it. */
export interface ListedItem {
  readonly kind: string;
  readonly reference: string;
  readonly name: string;
}

/**
 * The latest version, kind and name of each wanted item, for selectors that float
 * (`{item}`, `{role}`). Reads the project's item listing page by page and stops once every
 * item is found; an item missing from the result has no version.
 */
export async function findLatestItems(projectId: string, itemIds: ReadonlySet<string>, signal?: AbortSignal): Promise<ReadonlyMap<string, ListedItem>> {
  const found = new Map<string, ListedItem>();
  await readListing(projectId, signal, (itemId, item) => {
    if (itemIds.has(itemId)) {
      found.set(itemId, item);
    }
    return found.size < itemIds.size;
  });
  return found;
}

/** The schema of a project's bindings artifact (process-governance.md PG-5). */
const BINDINGS_SCHEMA = "dmw-bindings/1";
/** Artifacts read at once while looking for the bindings. */
const BINDINGS_READ_BATCH = 8;

/**
 * Which item fills each role in the project (role name → item ID), from its bindings
 * artifact: at most one per project. No route names that artifact, so this reads the
 * project's artifacts a batch at a time until it finds it; empty if the project has none.
 */
export async function findRoleBindings(projectId: string, signal?: AbortSignal): Promise<ReadonlyMap<string, string>> {
  const artifacts: string[] = [];
  await readListing(projectId, signal, (_itemId, item) => {
    if (item.kind === "artifact") {
      artifacts.push(item.reference);
    }
    return true;
  });
  for (let start = 0; start < artifacts.length; start += BINDINGS_READ_BATCH) {
    const batch = artifacts.slice(start, start + BINDINGS_READ_BATCH);
    const roles = await Promise.all(
      batch.map((reference) => requestJson({ method: "GET", path: itemPath(reference), signal, decodeResponse: decodeRoleBindings })),
    );
    const found = roles.find((candidate) => candidate !== null);
    if (found !== undefined) {
      return found;
    }
  }
  return new Map();
}

/** The roles of a bindings artifact; `null` for any other item. */
function decodeRoleBindings(body: unknown): ReadonlyMap<string, string> | null {
  const definition = readObject(body, "item version")["definition"];
  if (!isJsonObject(definition) || definition["schema"] !== BINDINGS_SCHEMA || !isJsonObject(definition["content"])) {
    return null;
  }
  const roles = definition["content"]["roles"];
  if (!isJsonObject(roles)) {
    return new Map();
  }
  return new Map(Object.entries(roles).flatMap(([role, item]) => (typeof item === "string" ? [[role, item] as const] : [])));
}

/** Calls `visit` for each listed item, page by page, until it returns `false` or the listing ends. */
async function readListing(projectId: string, signal: AbortSignal | undefined, visit: (itemId: string, item: ListedItem) => boolean): Promise<void> {
  let offset = 0;
  for (;;) {
    const page = await requestJson({
      method: "GET",
      path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/items`, { offset }),
      signal,
      decodeResponse: (body) => {
        const listing = readObject(body, "item listing");
        return {
          total: readInteger(listing, "total_item_count"),
          items: readArray(listing["items"], "items", (item) => {
            const entry = readObject(item, "item");
            return { itemId: readString(entry, "item_id"), item: { kind: readString(entry, "kind"), reference: readString(entry, "reference"), name: readString(entry, "name") } };
          }),
        };
      },
    });
    for (const { itemId, item } of page.items) {
      if (!visit(itemId, item)) {
        return;
      }
    }
    offset += page.items.length;
    if (page.items.length === 0 || offset >= page.total) {
      return;
    }
  }
}

function itemPath(reference: string): `/${string}` {
  return `/content/items/${encodeURIComponent(reference).replaceAll("%40", "@")}`;
}

export function decodeProcessItem(body: unknown): ProcessItem {
  const item = readObject(body, "item version");
  const reference = readString(item, "reference");
  const name = readString(item, "name");
  const kind = readString(item, "kind");
  const definition = isJsonObject(item["definition"]) ? item["definition"] : null;
  if (kind === "workflow" && definition !== null) {
    return { kind: "workflow", workflow: decodeWorkflow(reference, definition) };
  }
  if (kind === "step" && definition !== null) {
    return { kind: "step", step: decodeStep(reference, readObject(definition["definition"], "step definition")) };
  }
  if (kind === "artifact") {
    return { kind: "artifact", artifact: { reference, name, madeBy: decodeMadeBy(item["made_by"]) } };
  }
  return { kind: "other", item: { reference, name, kind } };
}

function decodeWorkflow(reference: string, content: JsonObject): WorkflowDefinition {
  return {
    reference,
    name: readString(content, "name"),
    description: readString(content, "description"),
    steps: readArray(content["steps"], "Workflow steps", (value) => decodeWorkflowStep(readObject(value, "Workflow step"))),
    exports: decodeBindings(content["exports"], "exports"),
  };
}

function decodeWorkflowStep(step: JsonObject): WorkflowDefinitionStep {
  const key = readString(step, "key");
  // `/1` has no roles: all its steps are the pipeline.
  const role = step["role"] === undefined ? "main" : readOneOf(step, "role", ROLES);
  const workflow = step["workflow"];
  if (typeof workflow === "string") {
    return { kind: "workflow", key, role, workflow };
  }
  return {
    kind: "step",
    key,
    role,
    step: readString(step, "step"),
    start: readOneOf(step, "start", STARTS),
    inputBindings: decodeBindings(step["input_bindings"], "input bindings"),
  };
}

function decodeBindings(value: unknown, context: string): Readonly<Record<string, OutputPartReference>> {
  if (value === undefined) {
    return {};
  }
  const bindings = readObject(value, context);
  return Object.fromEntries(
    Object.entries(bindings).map(([name, binding]) => {
      const part = readObject(binding, `${context} ${name}`);
      return [name, { fromStep: readString(part, "from_step"), part: readString(part, "part") }];
    }),
  );
}

function decodeStep(reference: string, definition: JsonObject): StepSummary {
  const kind = readOneOf(definition, "kind", STEP_KINDS);
  const tool = definition["tool"];
  return {
    reference,
    name: readString(definition, "name"),
    description: readString(definition, "description"),
    kind,
    tool: kind === "tool" && typeof tool === "string" ? tool : null,
    // Agent steps fill placeholders; tool steps fill tool inputs. Both use selector sources.
    selectorReads: [...selectorReadsOf(definition["placeholders"]), ...(kind === "tool" ? selectorReadsOf(definition["inputs"]) : [])],
    proposes: proposedTarget(definition["propose"]),
  };
}

/** Every selector source, with the items it names (floating `{item}`, pinned `{version}`, or `{role}`). */
function selectorReadsOf(sources: unknown): readonly SelectorRead[] {
  if (!isJsonObject(sources)) {
    return [];
  }
  const reads: SelectorRead[] = [];
  for (const [input, source] of Object.entries(sources)) {
    const selector = isJsonObject(source) && source["source"] === "selector" ? source["selector"] : null;
    if (!isJsonObject(selector) || typeof selector["kind"] !== "string") {
      continue;
    }
    const targets = Object.values(selector).flatMap((value) => (Array.isArray(value) ? value : [value]).map(itemTargetOf).filter((target) => target !== null));
    reads.push({ input, selector: selector["kind"], targets });
  }
  return reads;
}

/** The item a step's `propose.as.item` names, if it proposes one. */
function proposedTarget(propose: unknown): ItemTarget | null {
  const as = isJsonObject(propose) ? propose["as"] : null;
  return isJsonObject(as) ? itemTargetOf(as["item"]) : null;
}

function itemTargetOf(value: unknown): ItemTarget | null {
  if (!isJsonObject(value) || Object.keys(value).length !== 1) {
    return null;
  }
  if (typeof value["item"] === "string") {
    return { by: "item", item: value["item"] };
  }
  if (typeof value["version"] === "string") {
    return { by: "version", version: value["version"] };
  }
  if (typeof value["role"] === "string") {
    return { by: "role", role: value["role"] };
  }
  return null;
}

/** A version merged from a change set that names no Workflow (seeded, or edited by hand) has no producer. */
function decodeMadeBy(value: unknown): ArtifactSummary["madeBy"] {
  if (value === undefined || value === null) {
    return null;
  }
  const madeBy = readObject(value, "made by");
  const workflow = readNullableString(madeBy, "workflow");
  return workflow === null ? null : { workflow, thread: readNullableString(madeBy, "thread") };
}

/** How many items of each kind the project's latest content version holds. */
export async function countItemsByKind(projectId: string, signal?: AbortSignal): Promise<ReadonlyMap<string, number>> {
  const counts = new Map<string, number>();
  await readListing(projectId, signal, (_itemId, item) => {
    counts.set(item.kind, (counts.get(item.kind) ?? 0) + 1);
    return true;
  });
  return counts;
}
