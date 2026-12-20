import { PlusIcon } from "@heroicons/react/24/outline";
import { useContext, useId, useSyncExternalStore } from "react";
import { useTranslation } from "react-i18next";
import { useProjectList } from "../../projects/projectContext";
import { NEW_TAB_PROJECT_PARAMETER, placeAddress, ROUTE_PATTERNS } from "../../shared/routing/appPaths";
import AppButton from "../../ui/buttons/AppButton";
import ButtonLink from "../../ui/buttons/ButtonLink";
import { APP_SECTIONS } from "../appSections";
import { closedTabLabel, routeIcon } from "./tabs/tabLabels";
import { usePaneQuery, useWorkspace } from "./useWorkspace";
import { WorkspaceControllerContext } from "./workspaceContext";

/**
 * The new tab's choices (SH-1a); /threads owns starting a new Thread and its permission checks. The page is outside
 * every project, so it opens at once; its choices open in the project of the tab whose "+" opened it, and only a
 * choice that needs a project and has none asks (`PlaceGate`). Below them, the tabs closed recently, newest first; one
 * chosen shows again in this tab (Johannes, 30 Nov 14:47).
 */
export default function NewTabPage() {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const opener = usePaneQuery()[0].get(NEW_TAB_PROJECT_PARAMETER);
  const inProject = (place: string) => (opener === null ? place : placeAddress(opener, place));
  const owner = useContext(WorkspaceControllerContext);
  if (owner === null) throw new Error("NewTabPage needs its tab's workspace owner (TabHost) above it.");
  const recentlyClosed = useSyncExternalStore(owner.subscribe, () => owner.getSnapshot().recentlyClosed);
  const { projects, mayChoose } = useProjectList();
  // A closed tab's saved title may show what is in its project: only for a project the person may open (a listed DMW core may not be, F62).
  const openableName = (projectId: string) =>
    projects.status !== "loaded"
      ? null
      : (projects.value.find((project) => project.projectId === projectId && mayChoose(project))?.name ?? null);
  const headingId = useId();
  return (
    <div className="mx-auto grid max-w-lg grid-cols-2 gap-3 py-12">
      <AppButton
        variant="primary"
        className="col-span-2"
        onClick={() => {
          workspace.open(inProject(ROUTE_PATTERNS.threads));
        }}
      >
        <PlusIcon className="h-5 w-5" aria-hidden="true" />
        {t("threads.prepare.run.newThread")}
      </AppButton>
      {APP_SECTIONS.map(({ id, path, labelKey, icon: Icon }) => (
        <ButtonLink key={id} to={inProject(path)} size="md">
          <Icon className="h-5 w-5" aria-hidden="true" />
          {t(labelKey)}
        </ButtonLink>
      ))}
      {recentlyClosed.length === 0 ? null : (
        <section className="col-span-2 mt-6" aria-labelledby={headingId}>
          <h2 id={headingId} className="app-label">
            {t("shell.tabs.recentlyClosed")}
          </h2>
          <ul>
            {recentlyClosed.map((closed, index) => {
              const Icon = routeIcon(closed.route);
              return (
                // The same tab may be closed twice: an entry is its place in the list.
                <li key={index}>
                  <AppButton
                    variant="ghost"
                    fullWidth
                    className="!justify-start"
                    onClick={() => {
                      owner.reopenClosed(index, workspace.tab);
                    }}
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span className="truncate">{closedTabLabel(closed, openableName, t)}</span>
                  </AppButton>
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </div>
  );
}
