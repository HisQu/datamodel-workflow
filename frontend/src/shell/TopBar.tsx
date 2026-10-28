import { ArrowsRightLeftIcon, ViewColumnsIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import ConnectionIndicator from "../serverStatus/ConnectionIndicator";
import NewerBuildNotice from "../serverStatus/NewerBuildNotice";
import HelpMenu from "../features/help/HelpMenu";
import ProjectMenu from "../projects/menu/ProjectMenu";
import AccountMenu from "./AccountMenu";
import TopbarControl from "../ui/buttons/TopbarControl";
import { classNames } from "../ui/styles/classNames";
import SectionBar from "./workspace/SectionBar";
import type { WorkspaceOwner } from "./workspace/useWorkspaceOwner";
import type { PaneId } from "./workspace/workspaceTypes";

/**
 * The one top bar, full width over both panes and their sidebars (F34, WA-10): the project
 * on the left; the sections and the split view's controls together in the middle (F65);
 * help and the account on the right. Language and theme live in Personal preferences,
 * Administration in the account menu (F14, option A).
 */
export default function TopBar({ owner }: { owner: WorkspaceOwner }) {
  const { t } = useTranslation();
  const splitOpen = owner.state.side !== null;

  return (
    <header className="app-topbar relative z-50 flex h-16 shrink-0 items-center gap-2">
      {/* The two sides grow alike, so the middle stays centred while they have room. */}
      <div className="flex min-w-max flex-1 basis-0 items-center">
        <h1 className="ml-4 text-xl font-semibold">{t("app.title")}</h1>
        <ProjectMenu className="ml-3" />
      </div>
      <div className="flex min-w-0 items-center gap-1">
        <SectionBar owner={owner} />
        {splitOpen && !owner.wide ? <PaneToggle shown={owner.state.active} onShow={owner.activate} /> : null}
        <TopbarControl
          className={classNames("px-2", splitOpen && "app-topbar-nav-button-active")}
          aria-pressed={splitOpen}
          aria-label={t("shell.split.toggle")}
          title={t(splitOpen ? "shell.split.close" : "shell.split.open")}
          onClick={owner.toggleSplit}
        >
          <ViewColumnsIcon className="h-4 w-4" aria-hidden="true" />
        </TopbarControl>
        {splitOpen ? (
          <TopbarControl className="px-2" aria-label={t("shell.split.swap")} title={t("shell.split.swap")} onClick={owner.binding.workspace.split.swap}>
            <ArrowsRightLeftIcon className="h-4 w-4" aria-hidden="true" />
          </TopbarControl>
        ) : null}
      </div>
      <div className="flex min-w-max flex-1 basis-0 items-center justify-end">
        <NewerBuildNotice className="mr-1" />
        <ConnectionIndicator className="mr-1" />
        <HelpMenu className="mr-1" />
        <AccountMenu className="mr-3" />
      </div>
    </header>
  );
}

/** Below 1024 px one pane shows; this switches between them, and each keeps its place (WA-10). */
function PaneToggle({ shown, onShow }: { shown: PaneId; onShow: (pane: PaneId) => void }) {
  const { t } = useTranslation();
  return (
    <div className="app-topbar-view-switch" role="group" aria-label={t("shell.pane.toggle")}>
      {(["main", "side"] as const).map((pane) => (
        <button
          key={pane}
          type="button"
          aria-pressed={shown === pane}
          aria-label={t(pane === "main" ? "shell.pane.showLeft" : "shell.pane.showRight")}
          onClick={() => { onShow(pane); }}
          className={classNames("app-topbar-nav-button app-topbar-view-button", shown === pane && "app-topbar-nav-button-active")}
        >
          {pane === "main" ? "L" : "R"}
        </button>
      ))}
    </div>
  );
}
