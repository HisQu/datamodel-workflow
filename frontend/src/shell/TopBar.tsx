import { useTranslation } from "react-i18next";
import ConnectionIndicator from "../serverStatus/ConnectionIndicator";
import NewerBuildNotice from "../serverStatus/NewerBuildNotice";
import { helpArticleOfMatches } from "../features/help/helpArticles";
import HelpMenu from "../features/help/HelpMenu";
import ProjectMenu from "../projects/menu/ProjectMenu";
import AccountMenu from "./AccountMenu";
import SectionBar from "./workspace/SectionBar";
import TabSwitcher from "./workspace/tabs/TabSwitcher";
import type { WorkspaceOwner } from "./workspace/useWorkspaceOwner";

/**
 * The one top bar, full width over the sidebar and the tabs (F34, WA-10): the project on the
 * left; the sections in the middle (F65), and on a narrow screen the list of open tabs;
 * help and the account on the right. Language and theme live in Personal preferences,
 * Administration in the account menu (F14, option A).
 */
export default function TopBar({ owner }: { owner: WorkspaceOwner }) {
  const { t } = useTranslation();

  return (
    <header className="app-topbar relative z-50 flex h-16 shrink-0 items-center gap-2">
      {/* The two sides grow alike, so the middle stays centred while they have room. */}
      <div className="flex min-w-max flex-1 basis-0 items-center">
        <h1 className="ml-4 text-xl font-semibold">{t("app.title")}</h1>
        <ProjectMenu className="ml-3" />
      </div>
      <div className="flex min-w-0 items-center gap-1">
        <SectionBar owner={owner} />
        {owner.wide ? null : <TabSwitcher controller={owner.controller} />}
      </div>
      <div className="flex min-w-max flex-1 basis-0 items-center justify-end">
        <NewerBuildNotice className="mr-1" />
        <ConnectionIndicator className="mr-1" />
        <HelpMenu className="mr-1" article={helpArticleOfMatches(owner.snapshot.activeMatches)} />
        <AccountMenu className="mr-3" />
      </div>
    </header>
  );
}
