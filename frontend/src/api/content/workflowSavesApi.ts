import { enumMembers, type ApiSchema } from "../apiSchema";
import { jsonBody, requestJson } from "../http/httpClient";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
} from "../http/jsonDecoding";

/**
 * "Save as Workflow" (FR-WF-3, `docs/components/reviews.md` R-8): picked entries of a
 * Thread's path become a Workflow, proposed as one change set for review. The answer names
 * the change set, so the web app can open its review.
 */

export interface WorkflowSavePick {
  /** A turn request or a human step entry on the path. */
  readonly entry: number;
  readonly key: string | null;
  readonly start: "automatic" | "on_request";
  /** The step's inputs whose values become defaults; the server reads each value from the entry. */
  readonly keep: readonly string[];
}

export interface WorkflowSave {
  readonly name: string;
  readonly description: string;
  readonly savedAt: number;
  readonly steps: readonly WorkflowSavePick[];
}

/** An input the saved process schema asks for at its start, unless the entry that fills it is picked too. */
export interface OpenInput {
  readonly name: string;
  /** In the reader's language. */
  readonly label: string;
  readonly filledBy: number | null;
}

/** A value the entry gave beyond the step's own defaults; `value` is `null` where a save can't keep it. */
export type GivenValue = ApiSchema<"GivenValueBody">;

/** An entry of the Run the save accepts as a step, as module C names it. */
export interface SaveCandidate {
  readonly entry: number;
  readonly kind: ApiSchema<"PickedKind">;
  /** A tool's step, a `step_turn` too. */
  readonly tool: boolean;
  readonly stepKey: string | null;
  /** The step version it ran; `null` for a reply. */
  readonly step: string | null;
  /** The start of a reply's first message; empty for a step. */
  readonly preview: string;
  readonly defaultStart: ApiSchema<"StepStart">;
  readonly openInputs: readonly OpenInput[];
  readonly given: readonly GivenValue[];
}

export interface SaveOffer {
  /** The Run's last entry, which the save is made at. */
  readonly savedAt: number;
  readonly candidates: readonly SaveCandidate[];
}

const CANDIDATE_KINDS = enumMembers<ApiSchema<"PickedKind">>({ step_turn: true, reply_turn: true, human_step: true });
const VALUE_KINDS = enumMembers<GivenValue["kind"]>({ text: true, choice: true, yes_no: true });
const STARTS = enumMembers<ApiSchema<"StepStart">>({ automatic: true, on_request: true });

function readCandidate(value: unknown): SaveCandidate {
  const candidate = readObject(value, "save candidate");
  return {
    entry: readInteger(candidate, "entry"),
    kind: readOneOf(candidate, "kind", CANDIDATE_KINDS),
    tool: readBoolean(candidate, "tool"),
    stepKey: readNullableString(candidate, "step_key"),
    step: readNullableString(candidate, "step"),
    preview: readString(candidate, "preview"),
    defaultStart: readOneOf(candidate, "default_start", STARTS),
    openInputs: readArray(candidate["open_inputs"], "open inputs", (item) => {
      const input = readObject(item, "open input");
      return {
        name: readString(input, "name"),
        label: readString(input, "label"),
        filledBy: readNullableInteger(input, "filled_by"),
      };
    }),
    given: readArray(candidate["given"], "given values", (item) => {
      const given = readObject(item, "given value");
      return {
        name: readString(given, "name"),
        label: readString(given, "label"),
        value: readNullableString(given, "value"),
        kind: readOneOf(given, "kind", VALUE_KINDS),
      };
    }),
  };
}

export function getSaveOffer(threadId: string, signal?: AbortSignal): Promise<SaveOffer> {
  return requestJson({
    method: "GET",
    path: `/threads/${encodeURIComponent(threadId)}/workflow-saves/candidates`,
    signal,
    decodeResponse: (body) => {
      const offer = readObject(body, "save offer");
      return {
        savedAt: readInteger(offer, "saved_at"),
        candidates: readArray(offer["candidates"], "save candidates", readCandidate),
      };
    },
  });
}

/** Propose the Workflow; returns the ID of the change set to review. */
export function saveAsWorkflow(threadId: string, save: WorkflowSave): Promise<string> {
  return requestJson({
    method: "POST",
    path: `/threads/${encodeURIComponent(threadId)}/workflow-saves`,
    body: jsonBody({
      name: save.name,
      description: save.description,
      saved_at: save.savedAt,
      steps: save.steps,
    }),
    decodeResponse: (body) => {
      const changeSet = readObject(
        readObject(readObject(body, "saved Workflow")["change_set"], "change set view")["change_set"],
        "change set",
      );
      return readString(changeSet, "change_set_id");
    },
  });
}
