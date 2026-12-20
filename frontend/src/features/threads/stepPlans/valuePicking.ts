import type { PlannedInput } from "../../../api/content/stepPlans";
import { pickViewsOf } from "../../workflows/presentation/resolvePresentation";
import type { AnnotationSetSource } from "./AnnotationSetPicker";

/** Where a value field picks: items in a project's library, recorded results in a project, annotation sets for a Run. */
export interface PickedIn {
  /** The project whose library an `item` input picks from (F38): wherever a value is given, a start too (#230). */
  readonly items?: string | undefined;
  /** The project whose undecided results a recorded-result input picks from (A8). */
  readonly results?: string | undefined;
  /** The Run whose documents an annotations input picks a reviewed annotation set for (#230). */
  readonly annotationSets?: AnnotationSetSource | undefined;
}

/** Whether the input's own picker edits it, and so states its need there. */
export function picksItsValue(input: PlannedInput, pickedIn: PickedIn): boolean {
  return (
    (input.takesItem && pickedIn.items !== undefined) ||
    (pickViewsOf(input.accepts, input.lineages).has("result") && pickedIn.results !== undefined) ||
    (input.takesAnnotationSet && pickedIn.annotationSets !== undefined)
  );
}
