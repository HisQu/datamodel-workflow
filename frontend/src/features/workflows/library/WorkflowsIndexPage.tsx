import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { NEW_ITEMS } from "./newItems";
import WorkflowLibrary from "./WorkflowLibrary";
import { useProjects } from "../../../projects/projectContext";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import DropdownChevron from "../../../ui/overlays/DropdownChevron";
import MenuButton from "../../../ui/overlays/MenuButton";
import { useHerePath, useNewThread, useThreadPreparation } from "../../threads/prepare";

/**
 * `/workflows` (F36, SB-19, #275): no library page. The project's Workflows lead, in the list every Workflow list
 * uses (`WorkflowLibrary`: favourites, then the ones used recently); a Workflow's view shows its steps and the items
 * they read. What can be made new waits behind one "New" menu, each prepared in the Thread view, by hand in its form
 * where it has one or with the agent (F37); in DMW's own project the preparation asks where to make it.
 */
export default function WorkflowsIndexPage() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  return (
    <div className="mx-auto max-w-3xl space-y-4 py-4">
      <div className="flex items-center justify-between gap-2 px-2">
        <h2 className="app-title text-xl font-bold">{t("sections.workflows")}</h2>
        {projectId === null ? null : <NewItemMenu projectId={projectId} />}
      </div>
      {projectId === null ? (
        <Link to={appPaths.projects()} className="app-link px-2 text-sm underline">
          {t("projects.needed.title")}
        </Link>
      ) : (
        <WorkflowLibrary projectId={projectId} landing />
      )}
    </div>
  );
}

/** "New": the items that can be made, hidden until asked for (#275). A permission the person lacks is said once, on
 * the button, with who can give it, not on each item (GS-8; the image review of 25 Nov, E2-V1). */
function NewItemMenu({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const newThread = useNewThread(projectId);
  const label = t("workflows.index.new");
  if (newThread.status === "notPermitted")
    return (
      <AppButton size="sm" requires={newThread.decision}>
        {label}
      </AppButton>
    );
  const items = NEW_ITEMS.map(
    (item) =>
      ({
        id: item.key,
        label: t(`authoring.library.new.${item.key}`),
        action: {
          kind: "select",
          onSelect: () => {
            preparation.prepare({
              kind: "author",
              projectId,
              returnTo: here,
              itemKind: item.kind,
              draft: null,
              name: "",
            });
          },
        },
      }) as const,
  );
  return (
    <MenuButton
      align="right"
      width="md"
      sections={[{ id: "new", items }]}
      renderTrigger={(trigger, open) => (
        <AppButton {...trigger} size="sm">
          {label}
          <DropdownChevron open={open} />
        </AppButton>
      )}
    />
  );
}
