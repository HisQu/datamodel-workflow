import { enumMembers, type ApiSchema } from "../../apiSchema";
import {
  JsonContractError,
  readArray,
  readBoolean,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../../http/jsonDecoding";
import { decodeRecord, oneOf, readStrings, VALUE_KINDS, type ValueKind } from "./selectorDecoders";
import { decodeStepDefinition, type StepDefinition } from "./stepDecoders";
import { WORK_AREAS, WORKFLOW_PURPOSES } from "../workflowsApi";

/**
 * The process items the authoring forms start from (processes.md P-1): a step, a
 * Workflow, an artifact or a prompt whole; a tool's declared interface without its code;
 * a skill's name and description; a label list whole.
 */

export type WorkflowContent = ApiSchema<"WorkflowContent">;
export type ArtifactContent = ApiSchema<"ArtifactContent">;
export type PromptContent = ApiSchema<"PromptContent">;
export type CapabilityOverridesContent = ApiSchema<"CapabilityOverridesContent">;
export type ToolParameter = ApiSchema<"ToolParameter">;

/** What a tool takes and gives (P-3): the step form offers exactly this. */
export interface ToolInterface {
  readonly name: string;
  readonly description: string;
  readonly inputs: Readonly<Record<string, ApiSchema<"ToolInput">>>;
  readonly parameters: Readonly<Record<string, ToolParameter>>;
  readonly outputs: Readonly<Record<string, { readonly kind: ValueKind; readonly description: string | null }>>;
}

export type LabelListContent = ApiSchema<"LabelListContent">;

export type ProcessItemContent =
  | { readonly kind: "step"; readonly definition: StepDefinition }
  | { readonly kind: "workflow"; readonly definition: WorkflowContent }
  | { readonly kind: "artifact"; readonly definition: ArtifactContent }
  | { readonly kind: "prompt"; readonly definition: PromptContent }
  | { readonly kind: "tool"; readonly definition: ToolInterface }
  | { readonly kind: "skill"; readonly definition: { readonly name: string; readonly description: string } }
  | { readonly kind: "label_list"; readonly definition: LabelListContent }
  | { readonly kind: "capability_overrides"; readonly definition: CapabilityOverridesContent };

const ROLES = enumMembers<ApiSchema<"WorkflowRole">>({ main: true, input: true });
const STARTS = enumMembers<ApiSchema<"StepStart">>({ automatic: true, on_request: true });
const MEDIA_TYPES = enumMembers<ApiSchema<"ArtifactMediaType">>({ "text/markdown": true, "application/json": true });

/** The `definition` member of an item version, by the item's kind; `null` for other kinds. */
export function decodeProcessItemContent(kind: string, value: unknown): ProcessItemContent | null {
  if (value === null || value === undefined) {
    return null;
  }
  const content = readObject(value, "definition");
  switch (kind) {
    case "step":
      return { kind, definition: decodeStepDefinition(content["definition"]) };
    case "workflow":
      return { kind, definition: decodeWorkflowContent(content) };
    case "artifact":
      return { kind, definition: decodeArtifactContent(content) };
    case "prompt":
      return { kind, definition: { kind: "prompt", name: readString(content, "name"), text: readString(content, "text") } };
    case "tool":
      return { kind, definition: decodeToolInterface(content) };
    case "skill":
      return { kind, definition: { name: readString(content, "name"), description: readString(content, "description") } };
    case "capability_overrides":
      return { kind, definition: decodeCapabilityOverrides(content) };
    case "label_list":
      return {
        kind,
        definition: {
          kind: "label_list",
          name: readString(content, "name"),
          description: readString(content, "description"),
          labels: readArray(content["labels"], "labels", (label) => {
            const entry = readObject(label, "label");
            return {
              key: readString(entry, "key"),
              name: readString(entry, "name"),
              description: readString(entry, "description"),
              guidelines: readString(entry, "guidelines"),
              examples: readStrings(entry["examples"], "examples"),
              ontology_terms: readStrings(entry["ontology_terms"], "ontology terms"),
            };
          }),
        },
      };
    default:
      return null;
  }
}

export function decodeWorkflowContent(content: JsonObject): WorkflowContent {
  const derivedFrom = content["derived_from"];
  const types = content["types"];
  // A list of sources and project types (processes.md P-18) stay, so saving the Workflow again keeps them.
  return {
    kind: "workflow",
    name: readString(content, "name"),
    description: readString(content, "description"),
    structure: { kind: "sequence" },
    steps: readArray(content["steps"], "Workflow steps", decodeWorkflowStep),
    exports: decodeRecord(content["exports"], "exports", decodeBinding),
    derived_from: typeof derivedFrom === "string" ? derivedFrom : Array.isArray(derivedFrom) ? readStrings(derivedFrom, "derived from") : null,
    ...(types === undefined || types === null ? {} : { types: readStrings(types, "types") }),
    ...keptWorkflowMembers(content),
  };
}

/**
 * The members the Workflow editor does not edit, kept as the server sent them so saving the
 * Workflow again keeps them (ADR-0032 D8: an editor keeps what it does not edit): its
 * lifecycle, its declared inputs (D3), its purpose (ADR-0031 D3), its work area and its
 * translations (processes.md P-20, P-21). The server checks the whole content when it is saved;
 * here only their shape is.
 */
function keptWorkflowMembers(content: JsonObject): Pick<WorkflowContent, "lifecycle" | "declared_inputs" | "purpose" | "theme" | "translations"> {
  const lifecycle = content["lifecycle"];
  const declared = content["declared_inputs"];
  const purpose = content["purpose"];
  const theme = content["theme"];
  const translations = content["translations"];
  return {
    ...(lifecycle === undefined || lifecycle === null ? {} : { lifecycle: readObject(lifecycle, "lifecycle") as WorkflowContent["lifecycle"] }),
    ...(declared === undefined || declared === null
      ? {}
      : { declared_inputs: readArray(declared, "declared inputs", (item) => readObject(item, "declared input")) as WorkflowContent["declared_inputs"] }),
    ...(purpose === undefined || purpose === null ? {} : { purpose: readOneOf(content, "purpose", WORKFLOW_PURPOSES) }),
    ...(theme === undefined || theme === null ? {} : { theme: readOneOf(content, "theme", WORK_AREAS) }),
    ...(translations === undefined || translations === null
      ? {}
      : {
          translations: Object.fromEntries(
            Object.entries(readObject(translations, "translations")).map(([language, value]) => {
              const translation = readObject(value, "translation");
              return [language, { name: readString(translation, "name"), description: readString(translation, "description") }];
            }),
          ),
        }),
  };
}

function decodeWorkflowStep(value: unknown): ApiSchema<"WorkflowStep"> {
  const step = readObject(value, "Workflow step");
  const key = readString(step, "key");
  // `dmw-workflow/1` has no roles: all its steps are the pipeline.
  const role = step["role"] === undefined ? "main" : readOneOf(step, "role", ROLES);
  if (typeof step["workflow"] === "string") {
    return { key, role, workflow: step["workflow"] };
  }
  return {
    key,
    role,
    step: readString(step, "step"),
    start: readOneOf(step, "start", STARTS),
    input_bindings: decodeRecord(step["input_bindings"], "input bindings", decodeBinding),
  };
}

function decodeBinding(value: unknown): ApiSchema<"InputBinding"> {
  const binding = readObject(value, "binding");
  return { from_step: readString(binding, "from_step"), part: readString(binding, "part") };
}

const OVERRIDE_ROUTE_KINDS = enumMembers<ApiSchema<"OverrideRouteKind">>({ agent: true, api_key: true });

function decodeCapabilityOverrides(content: JsonObject): CapabilityOverridesContent {
  return {
    kind: "capability_overrides",
    name: readString(content, "name"),
    description: readString(content, "description"),
    entries: readArray(content["entries"], "entries", (item) => {
      const entry = readObject(item, "entry");
      const value = entry["value"];
      if (typeof value !== "boolean" && typeof value !== "number" && typeof value !== "string") {
        throw new JsonContractError('Expected "value" to be a boolean, a number or a string.');
      }
      return {
        route_kind: readOneOf(entry, "route_kind", OVERRIDE_ROUTE_KINDS),
        route_match: readString(entry, "route_match"),
        model_match: readString(entry, "model_match"),
        key: readString(entry, "key"),
        value,
        note: readString(entry, "note"),
      };
    }),
  };
}

export function decodeArtifactContent(content: JsonObject): ArtifactContent {
  return {
    kind: "artifact",
    name: readString(content, "name"),
    media_type: readOneOf(content, "media_type", MEDIA_TYPES),
    schema: readString(content, "schema"),
    derived_from: content["derived_from"] === null || content["derived_from"] === undefined ? [] : readStrings(content["derived_from"], "derived from"),
    content: content["content"],
  };
}

function decodeToolInterface(content: JsonObject): ToolInterface {
  return {
    name: readString(content, "name"),
    description: readString(content, "description"),
    inputs: decodeRecord(content["inputs"], "tool inputs", (value) => {
      const input = readObject(value, "tool input");
      return {
        accepts: readArray(input["accepts"], "accepts", (kind) => oneOf(kind, VALUE_KINDS, "value kind")),
        required: readBoolean(input, "required"),
        description: optionalText(input["description"]),
      };
    }),
    parameters: decodeRecord(content["parameters"], "tool parameters", decodeToolParameter),
    outputs: decodeRecord(content["outputs"], "tool outputs", (value) => {
      const output = readObject(value, "tool output");
      return { kind: readOneOf(output, "kind", VALUE_KINDS), description: optionalText(output["description"]) };
    }),
  };
}

export function decodeToolParameter(value: unknown): ToolParameter {
  const parameter = readObject(value, "tool parameter");
  const description = optionalText(parameter["description"]);
  const type = readString(parameter, "type");
  switch (type) {
    case "boolean":
      return { type, default: typeof parameter["default"] === "boolean" ? parameter["default"] : null, description };
    case "integer":
    case "number":
      return { type, minimum: optionalNumber(parameter["minimum"]), maximum: optionalNumber(parameter["maximum"]), default: optionalNumber(parameter["default"]), description };
    case "string":
      return { type, pattern: optionalText(parameter["pattern"]), default: optionalText(parameter["default"]), description };
    case "enum":
      return { type, values: readStrings(parameter["values"], "enum values"), default: optionalText(parameter["default"]), description };
    default:
      throw new JsonContractError(`Unknown tool parameter type "${type}".`);
  }
}

function optionalText(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}

function optionalNumber(value: unknown): number | null {
  return typeof value === "number" ? value : null;
}
