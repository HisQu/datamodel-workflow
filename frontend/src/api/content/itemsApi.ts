import { requestBlob, requestJson, withQuery } from "../http/httpClient";
import type { ApiSchema } from "../apiSchema";
import {
  isJsonObject,
  readArray,
  readBoolean,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import { ITEM_KINDS, type ItemKind } from "./reviewDecoders";
import { decodeLabelTexts, type ServedLabelTexts } from "./authoring/labelTexts";
import { readStrings } from "./authoring/selectorDecoders";
import { readableJsonText } from "../../shared/formatting/readableJson";
import { itemIdOf } from "./processDefinitions";
import { decodeQuestionContent, type QuestionContent } from "./questionContent";

/**
 * One project item at one exact version (`GET /content/items/{version ref}`): an ontology
 * module, shapes, a competency question, a few-shot example or a definition. The web app
 * shows it as its stored text: canonical Turtle, or the content as formatted JSON.
 */
export interface ItemVersion {
  readonly reference: string;
  readonly itemId: string;
  readonly kind: ItemKind;
  readonly name: string;
  readonly description?: string | null;
  readonly text: string;
  readonly textIsTurtle: boolean;
  /** The content of a process definition (prompt, skill, artifact, …), as stored. */
  readonly definition: JsonObject | null;
  /** A prompt's text or a skill's instructions: the Markdown the item is written in, read as text; `null` for other items. */
  readonly markdown: string | null;
  /** What a competency question holds; absent or `null` for any other item. */
  readonly question?: QuestionContent | null;
  /** A Python tool's environment, as the server reads it from the code's script block; absent or `null` for any other item. */
  readonly environment?: ToolEnvironment | null;
  /** A tool's inputs, settings and outputs, each with its label and description in the person's language; absent or `null` for any other item. */
  readonly toolTexts?: ToolTexts | null;
  /** A label list's texts of its labels, in the person's language; absent or `null` for any other item. */
  readonly labelTexts?: ServedLabelTexts | null;
  /** Where it lives (F63), as the server says it: the project holding it; absent from a server without it. */
  readonly home?: ItemHolder | null;
}

/** The project whose content holds an item, named where it still exists, and whether it is DMW's own, the DMW basis. */
export interface ItemHolder {
  readonly projectId: string;
  readonly projectName: string | null;
  readonly basis: boolean;
}

export type ToolEnvironment = ApiSchema<"ToolEnvironmentBody">;
export type ToolPartText = ApiSchema<"ToolPartTextBody">;
export type ToolTexts = ApiSchema<"ToolTextsBody">;

/** Where a definition keeps its Markdown body: a prompt's `text`, a skill's `body` (prompts.py, skills.py). */
const MARKDOWN_BODIES: Partial<Record<ItemKind, string>> = { prompt: "text", skill: "body" };

export function getItemVersion(reference: string, signal?: AbortSignal): Promise<ItemVersion> {
  return requestJson({
    method: "GET",
    path: `/content/items/${encodeURIComponent(reference).replaceAll("%40", "@")}`,
    signal,
    decodeResponse: readItemVersion,
  });
}

/** The projects the person may read that show an exact item version, its own first (Q-37); refused or not found as the item is. */
export function readItemProjects(reference: string, signal?: AbortSignal): Promise<readonly string[]> {
  return requestJson({
    method: "GET",
    path: `/content/items/${encodeURIComponent(reference).replaceAll("%40", "@")}/projects`,
    signal,
    decodeResponse: (body) => readStrings(readObject(body, "item projects")["project_ids"], "item projects"),
  });
}

/**
 * Where an item version shows (`GET /content/items/{version ref}/projects`): `ownProjectId` holds
 * it, where the person may read that project. Required here, so a server without it never makes a
 * form copy what it should replace; navigation reads the list alone (`readItemProjects`).
 */
export interface ItemShowing {
  readonly projectIds: readonly string[];
  readonly ownProjectId: string | null;
}

export function readItemShowing(reference: string, signal?: AbortSignal): Promise<ItemShowing> {
  return requestJson({
    method: "GET",
    path: `/content/items/${encodeURIComponent(reference).replaceAll("%40", "@")}/projects`,
    signal,
    decodeResponse: (body) => {
      const showing = readObject(body, "item projects");
      return {
        projectIds: readStrings(showing["project_ids"], "item projects"),
        ownProjectId: readNullableString(showing, "own_project_id"),
      };
    },
  });
}

/** The item version's stored file, byte for byte, read as text (`GET /content/items/{version ref}/file`): a tool's header and code. */
export async function readItemFile(reference: string, signal?: AbortSignal): Promise<string> {
  const file = await requestBlob({
    method: "GET",
    accept: "application/octet-stream",
    path: `/content/items/${encodeURIComponent(reference).replaceAll("%40", "@")}/file`,
    signal,
  });
  return file.text();
}

/**
 * The item with this ID at one commit of the project content, such as a change set's head, or
 * at its latest (`null`) (`GET /projects/{project}/content/items/by-id/{item}`): one read, where
 * listing every item would page through all of them. `resource_not_found` when the commit holds
 * no such item.
 */
export function getItemVersionById(
  projectId: string,
  itemId: string,
  commit: string | null,
  signal?: AbortSignal,
): Promise<ItemVersion> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/items/by-id/${encodeURIComponent(itemId)}`, {
      version: commit,
    }),
    signal,
    decodeResponse: readItemVersion,
  });
}

/**
 * The item the project binds to `role` at its content version `commit` (`null`: the latest), such
 * as its document view (`GET /projects/{project}/content/roles/{role}`, PG-5). `resource_not_found`
 * when it binds none there.
 */
export function getRoleItem(
  projectId: string,
  role: string,
  commit: string | null,
  signal?: AbortSignal,
): Promise<ItemVersion> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/roles/${encodeURIComponent(role)}`, {
      version: commit,
    }),
    signal,
    decodeResponse: readItemVersion,
  });
}

function readItemVersion(body: unknown): ItemVersion {
  const item = readObject(body, "item version");
  const rdf = item["rdf"] === null || item["rdf"] === undefined ? null : readObject(item["rdf"], "RDF item");
  const content =
    item["competency_question"] ?? item["few_shot_example"] ?? item["derivation_rule"] ?? item["definition"] ?? null;
  const itemReference = readString(item, "reference");
  const kind = readOneOf(item, "kind", ITEM_KINDS);
  const definition = isJsonObject(item["definition"]) ? item["definition"] : null;
  const markdownField = MARKDOWN_BODIES[kind];
  const markdown = markdownField === undefined || definition === null ? undefined : definition[markdownField];
  return {
    reference: itemReference,
    itemId: itemIdOf(itemReference),
    kind,
    name: readString(item, "name"),
    description: typeof item["description"] === "string" ? item["description"] : null,
    text: rdf !== null ? readString(rdf, "turtle") : readableJsonText(content),
    textIsTurtle: rdf !== null,
    definition,
    markdown: typeof markdown === "string" ? markdown : null,
    question: kind === "competency_question" ? decodeQuestionContent(item["competency_question"]) : null,
    environment: decodeToolEnvironment(item["environment"]),
    toolTexts: decodeToolTexts(item["tool_texts"]),
    labelTexts: decodeLabelTexts(item["label_texts"]),
    home: decodeHolder(item["home"]),
  };
}

function decodeHolder(value: unknown): ItemHolder | null {
  if (value === null || value === undefined) return null;
  const home = readObject(value, "item home");
  return {
    projectId: readString(home, "project_id"),
    projectName: readNullableString(home, "project_name"),
    basis: readBoolean(home, "basis"),
  };
}

function decodeToolEnvironment(value: unknown): ToolEnvironment | null {
  if (value === null || value === undefined) {
    return null;
  }
  const environment = readObject(value, "tool environment");
  return {
    requires_python: readString(environment, "requires_python"),
    dependencies: readArray(environment["dependencies"], "dependencies", (dependency) =>
      readString({ dependency }, "dependency"),
    ),
    exclude_newer: readString(environment, "exclude_newer"),
  };
}

function decodeToolTexts(value: unknown): ToolTexts | null {
  if (value === null || value === undefined) return null;
  const texts = readObject(value, "tool texts");
  const parts = (member: string): Record<string, ToolPartText> =>
    Object.fromEntries(
      Object.entries(readObject(texts[member], member)).map(([name, part]) => {
        const text = readObject(part, name);
        return [
          name,
          { label: readNullableString(text, "label"), description: readNullableString(text, "description") },
        ];
      }),
    );
  return { inputs: parts("inputs"), settings: parts("settings"), outputs: parts("outputs") };
}

/** The two sides of a changed item. An added item has no `before`, a removed one no `after`. */
export interface ItemVersionPair {
  readonly before: ItemVersion | null;
  readonly after: ItemVersion | null;
}

/** Both versions of a change, read side by side; a missing reference reads as `null`. */
export async function getItemVersionPair(
  before: string | null,
  after: string | null,
  signal?: AbortSignal,
): Promise<ItemVersionPair> {
  const read = (reference: string | null) =>
    reference === null ? Promise.resolve(null) : getItemVersion(reference, signal);
  const [beforeVersion, afterVersion] = await Promise.all([read(before), read(after)]);
  return { before: beforeVersion, after: afterVersion };
}
