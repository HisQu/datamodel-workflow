import { APP_SECTIONS, sectionOfPath, type AppSectionId } from "../appSections";
import { pathnameOf } from "./workspaceAddress";
import type { AppPath, PaneId } from "./workspaceTypes";

/** How the section bar marks one section (F22, refined 27 Oct). */
export interface SectionMark {
  /** Shown in the main (left) pane. */
  readonly left: boolean;
  /** Shown in the second (right) pane. */
  readonly right: boolean;
  /** Shown in the pane last worked in: the brighter fill, and in split view the outline. */
  readonly active: boolean;
}

/**
 * Each section's mark. Both open sections are filled; the active pane's is brighter and
 * outlined; "L" and "R" say which pane is which, both letters when the panes show the same
 * section. With no split, one section is filled as before.
 */
export function sectionMarks(mainPath: AppPath, sidePath: AppPath | null, activePane: PaneId): ReadonlyMap<AppSectionId, SectionMark> {
  const leftSection = sectionOfPath(pathnameOf(mainPath));
  const rightSection = sidePath === null ? null : sectionOfPath(pathnameOf(sidePath));
  const marks = new Map<AppSectionId, SectionMark>();
  for (const { id } of APP_SECTIONS) {
    const left = id === leftSection;
    const right = id === rightSection;
    const active = sidePath === null ? left : activePane === "main" ? left : right;
    marks.set(id, { left, right, active });
  }
  return marks;
}
