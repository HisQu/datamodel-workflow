/**
 * A person's own profile and settings. Other features use these parts: the reasoning level
 * choice per agent, which Administration › Installation offers for the installation's levels.
 */
export { agentLevelsOf, levelChoices, STANDARD_LEVEL, type AgentLevels } from "./preferences/reasoningLevels";
export { changePreferences, useUserPreferences } from "./preferences/userPreferences";
export { useReadingWidth } from "./preferences/readingWidth";
