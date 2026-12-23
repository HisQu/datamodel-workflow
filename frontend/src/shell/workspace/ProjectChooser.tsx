import { useTranslation } from "react-i18next";
import ProjectList from "../../projects/list/ProjectList";
import { useProjectList } from "../../projects/projectContext";
import StatusMessage from "../../ui/feedback/StatusMessage";

/** Where opening the place would be a guess between projects, the person chooses; the choice completes the address. */
export default function ProjectChooser({
  choices,
  onChoose,
}: {
  choices: readonly string[];
  onChoose: (projectId: string) => void;
}) {
  const { t } = useTranslation();
  const { projects } = useProjectList();
  const choosable =
    projects.status === "loaded" ? projects.value.filter(({ projectId }) => choices.includes(projectId)) : [];
  return (
    <div className="max-w-2xl space-y-4 p-4">
      <StatusMessage tone="info" title={t("projects.placeChooser.title")}>
        {choosable.length === 0 ? t("projects.placeChooser.none") : t("projects.placeChooser.text")}
      </StatusMessage>
      <ProjectList projects={choosable} onChoose={onChoose} />
    </div>
  );
}
