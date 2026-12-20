import { isAllowed } from "../../../api/access/decisions";
import { chosenProjectDecision, useProjects } from "../../../projects/projectContext";
import { appPaths } from "../../../shared/routing/appPaths";
import { useThreadPreparation } from "../../threads/prepare";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";

/**
 * Importieren (web-app.md WA-12): opens the import's preparation in the Thread view beside
 * Documents, for the corpus worked in; open already, its tab is focused. `null` while no project is
 * chosen, its corpora aren't read, or the person may not propose changes in it.
 */
export function useImportPreparation(): (() => void) | null {
  const projects = useProjects();
  const { corpora, selectedCorpus } = useCorpusSelection();
  const { prepare } = useThreadPreparation();
  const projectId = projects.selectedProjectId;
  // The corpus worked in names the import: opened before it is known, the same import would be another one.
  if (
    projectId === null ||
    (corpora !== null && corpora.status !== "loaded") ||
    !isAllowed(chosenProjectDecision(projects, "propose_change"))
  ) {
    return null;
  }
  return () => {
    prepare(
      { kind: "import", projectId, corpusId: selectedCorpus?.corpusId ?? null, returnTo: appPaths.sources() },
      { focusSameWork: true },
    );
  };
}
