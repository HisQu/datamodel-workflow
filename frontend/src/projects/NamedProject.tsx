import { useContext } from "react";
import { Link } from "react-router";
import { AnotherProject } from "../errors/ErrorNotice";
import { appPaths, placeAddress } from "../shared/routing/appPaths";
import { ProjectContext } from "./projectContext";

/**
 * A project a notice names, as the projects list has it (the web's one owner of project names):
 * a link to it where the reader may open it (P-B), its name otherwise, and "of another project"
 * outside the projects. The name is the element's own text, never parsed as markup (Sol B1).
 */
export default function NamedProject({ projectId }: { projectId: string }) {
  const context = useContext(ProjectContext);
  const listed =
    context?.projects.status === "loaded"
      ? context.projects.value.find((candidate) => candidate.projectId === projectId)
      : undefined;
  if (context === null || listed === undefined) return <AnotherProject />;
  return context.mayChoose(listed) ? (
    <Link to={placeAddress(listed.projectId, appPaths.projectSettings())} className="app-link">
      {listed.name}
    </Link>
  ) : (
    <span>{listed.name}</span>
  );
}
