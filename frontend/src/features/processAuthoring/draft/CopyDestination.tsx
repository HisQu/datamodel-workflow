import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { isOwnItem } from "./itemEdits";

/**
 * Where a change to an item this project doesn't hold, such as one of the DMW library, is saved
 * (IM-PROJECTS, 24 Nov: DMW items are taken as the start of new ones; audit E3): as this
 * project's own copy, named, the source left as it is. Nothing for the project's own item, or
 * while that is read; the save decides by the same rule (`itemEditAt`).
 */
export default function CopyDestination({ projectId, reference }: { projectId: string; reference: string }) {
  const { t } = useTranslation();
  const projects = useProjects().projects;
  const load = useCallback((signal: AbortSignal) => isOwnItem(projectId, reference, signal), [projectId, reference]);
  const { state } = useLoad(load);
  if (state.status !== "loaded" || state.value) return null;
  const name = projects.status === "loaded" ? projects.value.find((project) => project.projectId === projectId)?.name : undefined;
  if (name === undefined) return null;
  return <p className="app-help-text text-xs">{t("authoring.edit.copyInProject", { project: name })}</p>;
}
