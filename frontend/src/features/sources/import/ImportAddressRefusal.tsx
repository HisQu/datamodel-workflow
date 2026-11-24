import { chosenProjectDecision, useProjects } from "../../../projects/projectContext";
import BlockedState from "../../../ui/feedback/BlockedState";
import { useImportPreparation } from "./useImportPreparation";

/**
 * The import address (`/documents/import`) where no import can start says why, in the words the
 * server's refusal has: a reader what importing needs and who gives it, DMW's own project that it
 * is read-only (audit E4). Nothing while the project's decisions load, or once an import can start.
 */
export default function ImportAddressRefusal() {
  const projects = useProjects();
  const startImport = useImportPreparation();
  if (startImport !== null || projects.selectedProject?.status !== "loaded") return null;
  return <BlockedState decision={chosenProjectDecision(projects, "propose_change")} />;
}
