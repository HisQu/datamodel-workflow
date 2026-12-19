import type { ReadingWidth } from "../../../api/userPreferencesApi";
import { useUserPreferences } from "./userPreferences";

/** Wider than any page's own width, and the whole width beside the sidebars; Wide stays visibly short of Full on a common
 * screen (the picture review, 19 Dec: max-w-7xl read as Full at 1600 px). */
const WIDER: Readonly<Record<Exclude<ReadingWidth, "standard">, string>> = { wide: "max-w-6xl", full: "max-w-none" };

/**
 * The width class of a page a person reads at length, the Run page and a reading round's document (#262): the page's
 * own unless the person chose a wider one in their preferences.
 */
export function useReadingWidth(standard: string): string {
  const width = useUserPreferences().preferences.readingWidth;
  return width === "standard" ? standard : WIDER[width];
}
