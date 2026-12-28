import {
  ArrowPathIcon,
  ChatBubbleLeftRightIcon,
  Cog6ToothIcon,
  LockClosedIcon,
  PlusIcon,
  Squares2X2Icon,
} from "@heroicons/react/24/outline";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { useSession } from "../../session/sessionContext";
import { sessionDecision } from "../../session/sessionMachine";
import { appPaths, placeAddress } from "../../shared/routing/appPaths";
import TopbarControl from "../../ui/buttons/TopbarControl";
import LoadStatus from "../../ui/feedback/LoadStatus";
import DropdownChevron from "../../ui/overlays/DropdownChevron";
import MenuButton, { type MenuSection } from "../../ui/overlays/MenuButton";
import NewProjectDialog from "../create/NewProjectDialog";
import { useProjectList, useProjects } from "../projectContext";

/**
 * The project menu in the top bar (web-app.md WA-5), as Linear's and Vercel's: the current
 * project with its settings, the other projects with a gear each, then "All projects…" and
 * "New project…". No flyout submenus. The DMW core shows, with a lock, to administrators
 * only (F62), and the trigger carries the same lock while a tab is in it. It names the project of the tab worked in, and choosing another moves that tab
 * there (`moveTo`); the other tabs stay in their projects (Q-37). While the projects load, and when they can't be
 * read, the menu says so and keeps everything that needs no list; the project it names then is the one the window
 * believes open, never a refused one (GS-8).
 */
export default function ProjectMenu({
  className,
  moveTo,
}: {
  className?: string;
  moveTo: (projectId: string) => void;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { session } = useSession();
  const { projects, selectedProjectId, mayChoose, reloadProjects } = useProjects();
  const { believed } = useProjectList();
  const [creating, setCreating] = useState(false);

  const known = selectedProjectId === null ? null : believed(selectedProjectId);
  const listed = projects.status === "loaded" ? projects.value : known?.kind === "open" ? [known.summary] : [];
  const current = listed.find((project) => project.projectId === selectedProjectId) ?? null;
  const naming = projects.status === "loading" && selectedProjectId !== null && known === null;
  const others = listed.filter((project) => project.projectId !== selectedProjectId && mayChoose(project));
  const settingsOf = (projectId: string) => () => {
    void navigate(placeAddress(projectId, appPaths.projectSettings()));
  };
  const gear = <Cog6ToothIcon className="h-4 w-4" />;

  const sections: MenuSection[] = [
    {
      id: "current",
      heading: current?.name,
      headingIsTitle: true,
      items:
        current === null
          ? []
          : [
              {
                id: "current-settings",
                label: t("projects.menu.settings"),
                icon: gear,
                action: { kind: "select", onSelect: settingsOf(current.projectId) },
              },
              {
                id: "current-issues",
                label: t("projects.menu.issues"),
                icon: <ChatBubbleLeftRightIcon className="h-4 w-4" />,
                action: {
                  kind: "select",
                  onSelect: () => {
                    void navigate(placeAddress(current.projectId, appPaths.projectIssues()));
                  },
                },
              },
            ],
    },
    {
      id: "others",
      heading: t(current === null ? "projects.menu.choose" : "projects.menu.switch"),
      items: others.map((project) => ({
        id: `project-${project.projectId}`,
        label: project.name,
        icon: project.installationOwned ? (
          <LockClosedIcon className="h-4 w-4" aria-label={t("projects.basis.core")} />
        ) : undefined,
        action: {
          kind: "select",
          onSelect: () => {
            moveTo(project.projectId);
          },
        },
        rowAction: {
          id: `settings-${project.projectId}`,
          label: t("projects.menu.settingsOf", { project: project.name }),
          icon: gear,
          onSelect: settingsOf(project.projectId),
        },
      })),
    },
    {
      id: "retry",
      items:
        projects.status === "failed"
          ? [
              {
                id: "retry-projects",
                label: t("errors.retry"),
                icon: <ArrowPathIcon className="h-4 w-4" />,
                action: { kind: "select", onSelect: reloadProjects },
              },
            ]
          : [],
    },
    {
      id: "all",
      items: [
        {
          id: "all-projects",
          label: t("projects.menu.allProjects"),
          icon: <Squares2X2Icon className="h-4 w-4" />,
          action: {
            kind: "select",
            onSelect: () => {
              void navigate(appPaths.projects());
            },
          },
        },
        // Refused, it stays in view with why: installation refusals appear where the action is (R3-5).
        {
          id: "new-project",
          label: t("projects.menu.newProject"),
          icon: <PlusIcon className="h-4 w-4" />,
          requires: sessionDecision(session, "create_project"),
          action: {
            kind: "select",
            onSelect: () => {
              setCreating(true);
            },
          },
        },
      ],
    },
  ];

  return (
    <>
      <MenuButton
        className={className}
        width="md"
        sections={sections}
        header={
          projects.status === "loaded" ? undefined : (
            <LoadStatus
              state={projects}
              loadingLabel={t("common.loading")}
              failedTitle={t("projects.menu.failed")}
              compact
            />
          )
        }
        renderTrigger={(trigger, open) => (
          <TopbarControl
            {...trigger}
            className="max-w-[min(14rem,100%)] gap-1 px-2"
            title={current?.name ?? t("projects.menu.label")}
          >
            <span className="sr-only">{t("projects.menu.label")}: </span>
            {current?.installationOwned === true ? (
              <LockClosedIcon className="h-4 w-4 shrink-0" aria-label={t("projects.basis.core")} />
            ) : null}
            <span className="truncate">{current?.name ?? t(naming ? "common.loading" : "projects.picker.choose")}</span>
            <DropdownChevron open={open} />
          </TopbarControl>
        )}
      />
      {creating ? (
        <NewProjectDialog
          onClose={() => {
            setCreating(false);
          }}
        />
      ) : null}
    </>
  );
}
