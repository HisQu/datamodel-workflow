import { ACCESS_REFUSALS, readDecision, type AccessRefusal, type Decision } from "../access/decisions";
import type { ApiSchema } from "../apiSchema";
import { jsonBody, requestJson, withQuery } from "../http/httpClient";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
} from "../http/jsonDecoding";
import { readThreadBindings, type ThreadBindings } from "./liveMessages";
import { PERMISSION_SOURCES, readKeptInputNotes, STEP_PROGRESS_STATES, type KeptInputNote } from "./threadDecoders";
import { forkChoiceBody, threadPath, type ForkChoice } from "./threadsApi";

/**
 * What a fork would make, read before it is made (T-10, D37): its preview, from the fork's own plan, with the fork
 * route's decision on it, and the Thread as it was at the fork point. Writes nothing; the fork itself is `forkThread`.
 */

export interface ForkPreviewStep {
  readonly stepKey: string;
  /** The step version the fork's Workflow runs under this key, which names it. */
  readonly step: string;
  readonly state: ApiSchema<"StepProgressState">;
  /** It keeps its result from the fork point. */
  readonly kept: boolean;
}

/** What a fork would keep and run, from the fork's own plan (D37), and whether the caller may make it. */
export interface ForkPreview {
  readonly atEntry: number;
  /** The fork's Workflow, whose definitions name its steps. */
  readonly workflow: string | null;
  readonly continueWithStep: string | null;
  readonly steps: readonly ForkPreviewStep[];
  readonly notes: readonly KeptInputNote[];
  /** The fork route's decision on this fork: the right to propose changes, then what the fork's own Workflow needs
   * (`RunAdmission`), which can differ from what the Run follows now; refused with what would open it. */
  readonly decision: Decision<AccessRefusal>;
  /** Whose need the refusal is, as the server's fork rule says (`permission_source`): the right to open a fork, or a
   * step of the fork's own process schema; null when the fork is allowed. */
  readonly permissionSource: ApiSchema<"PermissionSource"> | null;
}

export function previewFork(
  threadId: string,
  projectId: string,
  choice: ForkChoice,
  signal?: AbortSignal,
): Promise<ForkPreview> {
  return requestJson({
    method: "POST",
    path: threadPath(threadId, "/fork-preview"),
    body: jsonBody(forkChoiceBody(choice)),
    signal,
    decodeResponse: (body) => {
      const preview = readObject(body, "fork preview");
      return {
        atEntry: readInteger(preview, "at_entry"),
        workflow: readNullableString(preview, "workflow"),
        continueWithStep: readNullableString(preview, "continue_with_step"),
        steps: readArray(preview["steps"], "fork preview steps", (item) => {
          const step = readObject(item, "fork preview step");
          return {
            stepKey: readString(step, "step_key"),
            step: readString(step, "step"),
            state: readOneOf(step, "state", STEP_PROGRESS_STATES),
            kept: readBoolean(step, "kept"),
          };
        }),
        notes: readKeptInputNotes(preview["kept_input_changes"]),
        decision: readDecision(readObject(preview["decision"], "fork decision"), ACCESS_REFUSALS, projectId),
        permissionSource:
          preview["permission_source"] == null ? null : readOneOf(preview, "permission_source", PERMISSION_SOURCES),
      };
    },
  });
}

/** The Thread as it was at an entry: what a fork there inherits unless it names other versions (T-10, RF-04). */
export interface ForkPoint {
  readonly atEntry: number;
  readonly bindings: ThreadBindings;
  readonly workflow: string | null;
}

export function readForkPoint(threadId: string, atEntry: number, signal?: AbortSignal): Promise<ForkPoint> {
  return requestJson({
    method: "GET",
    path: withQuery(threadPath(threadId, "/fork-point"), { at_entry: atEntry }),
    signal,
    decodeResponse: (body) => {
      const point = readObject(body, "fork point");
      return {
        atEntry: readInteger(point, "at_entry"),
        bindings: readThreadBindings(point["bindings"]),
        workflow: readNullableString(point, "workflow"),
      };
    },
  });
}
