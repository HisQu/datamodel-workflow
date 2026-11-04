import type { ShownStatement } from "../../../../knowledgeData/abox/aboxViewModel";
import type { PlacedStatement } from "../regestParts";

/** A line concluded from others (Daniel's *erschlossen*), and the lines it rests on. */
export interface Conclusion {
  readonly line: ShownStatement<PlacedStatement>;
  /** The keys (`shown.key`) of the lines it rests on, in reading order. */
  readonly premises: readonly string[];
}

/** How a project's statements name what they are concluded from (C-B7 AB-5): the profile's `conclusions`. */
export interface ConclusionShape {
  readonly premises: string;
}

/** Red first: finds none yet. */
export function conclusionsOf(_lines: readonly ShownStatement<PlacedStatement>[], _shape: ConclusionShape | null): Conclusion[] {
  return [];
}

/** Red first: shows the line as it is. */
export function withoutPremiseRows(line: ShownStatement<PlacedStatement>, _shape: ConclusionShape): ShownStatement<PlacedStatement> {
  return line;
}
