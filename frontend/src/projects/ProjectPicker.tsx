import { useTranslation } from "react-i18next";
import { useProjects } from "./projectContext";

const NO_PROJECT = "";

/** The project switch in the top bar. Hidden while the list loads or has failed. */
export default function ProjectPicker({ className }: { className?: string }) {
  const { t } = useTranslation();
  const { projects, selectedProjectId, selectProject } = useProjects();

  if (projects.status !== "loaded" || projects.value.length === 0) {
    return null;
  }
  return (
    <label className={`app-topbar-control ${className ?? ""}`}>
      <span className="sr-only">{t("projects.picker.label")}</span>
      <select
        className="app-topbar-select max-w-[8.5rem]"
        value={selectedProjectId ?? NO_PROJECT}
        onChange={(event) => {
          if (event.target.value !== NO_PROJECT) {
            selectProject(event.target.value);
          }
        }}
      >
        {selectedProjectId === null ? <option value={NO_PROJECT}>{t("projects.picker.choose")}</option> : null}
        {projects.value.map((project) => (
          <option key={project.projectId} value={project.projectId}>
            {project.name}
          </option>
        ))}
      </select>
    </label>
  );
}
