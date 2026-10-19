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
  ItemRead,
  OutputPartReference,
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
  | { readonly kind: "other"; readonly reference: string };

export const STEP_KINDS = enumMembers<StepKind>({ agent: true, human: true, tool: true });
const ROLES = enumMembers<WorkflowStepRole>({ main: true, input: true });
const STARTS = enumMembers<WorkflowStepStart>({ automatic: true, on_request: true });

export function readProcessItem(reference: string, signal?: AbortSignal): Promise<ProcessItem> {
  return requestJson({
    method: "GET",
    path: `/content/items/${encodeURIComponent(reference).replaceAll("%40", "@")}`,
    signal,
    decodeResponse: decodeProcessItem,
  });
}

/** An item as the project's listing names it. */
export interface ListedItem {
  readonly kind: string;
  readonly reference: string;
}

/**
 * The latest version and kind of each wanted item, for selectors that float (`{item}`).
 * Reads the project's item listing page by page and stops once every item is found; an
 * item missing from the result has no version.
 */
export async function findLatestItems(projectId: string, itemIds: ReadonlySet<string>, signal?: AbortSignal): Promise<ReadonlyMap<string, ListedItem>> {
  const found = new Map<string, ListedItem>();
  let offset = 0;
  while (found.size < itemIds.size) {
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
            return { itemId: readString(entry, "item_id"), kind: readString(entry, "kind"), reference: readString(entry, "reference") };
          }),
        };
      },
    });
    for (const item of page.items) {
      if (itemIds.has(item.itemId)) {
        found.set(item.itemId, { kind: item.kind, reference: item.reference });
      }
    }
    offset += page.items.length;
    if (page.items.length === 0 || offset >= page.total) {
      break;
    }
  }
  return found;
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
  return { kind: "other", reference };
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
    itemReads: [...itemReadsOf(definition["placeholders"]), ...(kind === "tool" ? itemReadsOf(definition["inputs"]) : [])],
  };
}

/** Every selector source that names an item (floating `{item}` or pinned `{version}`). */
function itemReadsOf(sources: unknown): readonly ItemRead[] {
  if (!isJsonObject(sources)) {
    return [];
  }
  const reads: ItemRead[] = [];
  for (const [input, source] of Object.entries(sources)) {
    if (!isJsonObject(source) || source["source"] !== "selector" || !isJsonObject(source["selector"])) {
      continue;
    }
    for (const value of Object.values(source["selector"])) {
      const item = itemSelectorTarget(value);
      if (item !== null) {
        reads.push({ input, item });
      }
    }
  }
  return reads;
}

function itemSelectorTarget(value: unknown): string | null {
  if (!isJsonObject(value)) {
    return null;
  }
  const keys = Object.keys(value);
  if (keys.length === 1 && typeof value["item"] === "string") {
    return value["item"];
  }
  if (keys.length === 1 && typeof value["version"] === "string") {
    return value["version"];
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
