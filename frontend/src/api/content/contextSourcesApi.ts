import { enumMembers, type ApiSchema } from "../apiSchema";
import { requestJson } from "../http/httpClient";
import { MODEL_USES, type ModelUse } from "./authoring/stepCatalogueApi";
import { isJsonObject, readArray, readInteger, readNullableString, readObject, readOneOf, readString, type JsonObject } from "../http/jsonDecoding";

/**
 * What the Workflow view's context map reads besides the definitions
 * (workflows.md, As built: resources and context): the reference vocabularies the project
 * binds, a tool item's runtime facts, and the size of an artifact. All read-only.
 */

/** A vocabulary bound to the role `reference_vocabularies` (checks.md TA-1). */
export interface BoundVocabulary {
  readonly name: string;
  /** The artifact version holding it; `null` if it could not be read. */
  readonly version: string | null;
  readonly terms: number;
  readonly triples: number;
  readonly problem: string | null;
}

export function readBoundVocabularies(projectId: string, signal?: AbortSignal): Promise<readonly BoundVocabulary[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/content/reference-vocabularies`,
    signal,
    decodeResponse: (body) =>
      readArray(readObject(body, "bound vocabularies")["vocabularies"], "vocabularies", (value) => {
        const vocabulary = readObject(value, "vocabulary");
        return {
          name: readString(vocabulary, "name"),
          version: readNullableString(vocabulary, "version"),
          terms: readInteger(vocabulary, "terms"),
          triples: readInteger(vocabulary, "triples"),
          problem: readNullableString(vocabulary, "problem"),
        };
      }),
  });
}

const RUNTIMES = enumMembers<ApiSchema<"ToolRuntime">>({ node: true, python: true });

/** What a tool item declares about how it runs (P-3): the sandbox's limits and model use. */
export interface ToolRuntimeFacts {
  readonly name: string;
  readonly runtime: ApiSchema<"ToolRuntime">;
  readonly modelUse: ModelUse;
  /** The embedding model it loads, as `id`; `null` without one. */
  readonly model: string | null;
  readonly limits: { readonly timeoutSeconds: number; readonly memoryMegabytes: number; readonly outputMegabytes: number };
}

export function readToolRuntime(reference: string, signal?: AbortSignal): Promise<ToolRuntimeFacts> {
  return requestJson({
    method: "GET",
    path: itemPath(reference),
    signal,
    decodeResponse: (body) => {
      const tool = definitionOf(body, "tool");
      const limits = readObject(tool["limits"], "tool limits");
      const model = tool["model"];
      return {
        name: readString(tool, "name"),
        runtime: readOneOf(tool, "runtime", RUNTIMES),
        modelUse: readOneOf(tool, "model_use", MODEL_USES),
        model: isJsonObject(model) ? readString(model, "id") : null,
        limits: {
          timeoutSeconds: readInteger(limits, "timeout_seconds"),
          memoryMegabytes: readInteger(limits, "memory_megabytes"),
          outputMegabytes: readInteger(limits, "output_megabytes"),
        },
      };
    },
  });
}

/** An artifact's size, and the workspace files it names if it is a reference vocabularies descriptor. */
export interface ArtifactFacts {
  /** UTF-8 bytes of its content as stored (JSON as compact text). */
  readonly bytes: number;
  readonly schema: string;
  /** For `dmw-reference-vocabularies/1`: each vocabulary's name and workspace path. */
  readonly workspaceFiles: readonly { readonly name: string; readonly path: string }[];
}

export const REFERENCE_VOCABULARIES_SCHEMA = "dmw-reference-vocabularies/1";

export function readArtifactFacts(reference: string, signal?: AbortSignal): Promise<ArtifactFacts> {
  return requestJson({
    method: "GET",
    path: itemPath(reference),
    signal,
    decodeResponse: (body) => {
      const artifact = definitionOf(body, "artifact");
      const content = artifact["content"];
      const schema = readString(artifact, "schema");
      const text = typeof content === "string" ? content : JSON.stringify(content);
      return { bytes: new TextEncoder().encode(text).length, schema, workspaceFiles: schema === REFERENCE_VOCABULARIES_SCHEMA && isJsonObject(content) ? workspaceFilesOf(content) : [] };
    },
  });
}

function workspaceFilesOf(content: JsonObject): ArtifactFacts["workspaceFiles"] {
  return readArray(content["vocabularies"], "vocabularies", (value) => {
    const vocabulary = readObject(value, "vocabulary");
    return { name: readString(vocabulary, "name"), path: readString(vocabulary, "path") };
  });
}

function definitionOf(body: unknown, kind: string): JsonObject {
  const item = readObject(body, "item version");
  if (readString(item, "kind") !== kind) {
    throw new Error(`${readString(item, "reference")} is not a ${kind}`);
  }
  return readObject(item["definition"], `${kind} definition`);
}

function itemPath(reference: string): `/${string}` {
  return `/content/items/${encodeURIComponent(reference).replaceAll("%40", "@")}`;
}
