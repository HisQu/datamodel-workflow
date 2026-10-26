import type { ComponentType } from "react";
import ResearchSpaceProjectSetting from "./releases/ResearchSpaceProjectSetting";

/**
 * Module D's sections of a project's settings page (F5). The page owns its layout and
 * order; each module lists the sections it owns, so the page imports no feature internals
 * and a module adds a setting without editing the page.
 */
export interface ProjectSettingSection {
  /** Stable, for anchors such as `#researchspace`. */
  readonly id: string;
  /** An i18n key. */
  readonly titleKey: string;
  readonly Component: ComponentType<{ projectId: string }>;
}

export const KNOWLEDGE_DATA_PROJECT_SETTINGS: readonly ProjectSettingSection[] = [
  { id: "researchspace", titleKey: "data.researchSpace.setting.title", Component: ResearchSpaceProjectSetting },
];
