import { createContext, useCallback } from "react";
import { setStoredString, useStoredString } from "../host";

/**
 * How much of each statement shows, as Daniel's viewer switches it for the whole page (his three levels): the
 * essentials (what each statement says); details (with the agent's notes and the evidence, folded); technical
 * (the evidence open). Essentials is the default, as his is (document-view.md, "Start in Essentials").
 */
export type DetailLevel = "essentials" | "details" | "technical";

export const DETAIL_LEVELS: readonly DetailLevel[] = ["essentials", "details", "technical"];
const STORAGE_KEY = "dmw.regest.detailLevel";

export const DetailLevelContext = createContext<DetailLevel>("details");

/** How a fold shows: left out, closed or open. */
export type FoldShown = "hidden" | "closed" | "open";

/**
 * The one rule for every fold of evidence and names at a level (#264: "collapsed fully" at the essentials): the
 * essentials leave it out, the details show it closed, the technical level open. A card's "mehr" reads at the details.
 */
export function foldAt(level: DetailLevel): FoldShown {
  return level === "essentials" ? "hidden" : level === "details" ? "closed" : "open";
}

/** The viewer's level, kept across pages and visits; a stored value that isn't a level reads as essentials. */
export function useDetailLevel(): readonly [DetailLevel, (level: DetailLevel) => void] {
  const stored = useStoredString(STORAGE_KEY);
  const level = DETAIL_LEVELS.find((each) => each === stored) ?? "essentials";
  const choose = useCallback((next: DetailLevel) => { setStoredString(STORAGE_KEY, next === "essentials" ? null : next); }, []);
  return [level, choose] as const;
}
