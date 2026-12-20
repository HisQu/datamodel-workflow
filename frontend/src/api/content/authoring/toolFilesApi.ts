import type { ApiSchema } from "../../apiSchema";
import { jsonBody, requestJson, withQuery } from "../../http/httpClient";
import { JsonContractError, readArray, readObject, readString, type JsonObject } from "../../http/jsonDecoding";

/**
 * A tool written by hand as the file it is stored as (IM-WORKFLOW-LISTS "A tool is a script
 * one can read and edit as code"): module B's starter file for a new tool, and its reading of
 * a file's text into the content a change set saves. Neither writes anything.
 */

export type ToolContent = ApiSchema<"ToolContent">;

/** What a file's text holds: the tool, or why it holds none yet, in the file format's own words. */
export type ToolFileReading =
  | { readonly kind: "tool"; readonly content: ToolContent }
  | { readonly kind: "problems"; readonly problems: readonly string[] };

export function readStarterToolFile(projectId: string, itemId: string, signal?: AbortSignal): Promise<string> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/tool-files/starter`, { item_id: itemId }),
    signal,
    decodeResponse: (body) => readString(readObject(body, "starter tool file"), "text"),
  });
}

export function readToolFile(projectId: string, text: string, signal?: AbortSignal): Promise<ToolFileReading> {
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/content/tool-files/read`,
    body: jsonBody({ text } satisfies ApiSchema<"ToolFileTextBody">),
    signal,
    decodeResponse: (body) => {
      const reading = readObject(body, "tool file reading");
      const content = reading["content"];
      if (content === null || content === undefined) {
        return {
          kind: "problems",
          problems: readArray(reading["problems"], "problems", (problem) => readString({ problem }, "problem")),
        };
      }
      const tool = readObject(content, "tool");
      if (!isToolContent(tool)) throw new JsonContractError("A tool file read into something other than a tool.");
      return { kind: "tool", content: tool };
    },
  });
}

/** The tool as module B read and checked it, passed on to the definition check and the change set as it came: only its kind and name are read here. */
function isToolContent(content: JsonObject): content is JsonObject & ToolContent {
  return content["kind"] === "tool" && typeof content["name"] === "string";
}
