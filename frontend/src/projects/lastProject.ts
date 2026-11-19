import { readStoredString, writeStoredString } from "../shared/storage/storedString";

/**
 * The project last worked in, kept in the browser. Nothing that names a place reads it
 * (Q-37): it is where a new tab and an address from before Q-37 open when the address
 * itself can't say. The key is the one the chosen project had before, so the last choice
 * carries over.
 */
const LAST_PROJECT_STORAGE_KEY = "dmw.selectedProject";

export function readLastProject(): string | null {
  return readStoredString(LAST_PROJECT_STORAGE_KEY);
}

/** Only `ProjectProvider` keeps it, from the tab worked in (`check-project-routes.mjs`). */
export function rememberLastProject(projectId: string): void {
  writeStoredString(LAST_PROJECT_STORAGE_KEY, projectId);
}
