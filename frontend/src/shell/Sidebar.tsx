import { Bars3Icon, ChevronLeftIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import SourcesSidebar from "../features/sources/sidebar/SourcesSidebar";
import ThreadsSidebar from "../features/threads/list/ThreadsSidebar";
import WorkflowsSidebar from "../features/workflows/library/WorkflowsSidebar";
import IconButton from "../ui/buttons/IconButton";
import { classNames } from "../ui/styles/classNames";
import type { SidebarSectionId } from "./appSections";

/** The sidebar's one width (UX-3). */
const SIDEBAR_WIDTH_CLASS = "w-[240px]";

interface SidebarProps {
  open: boolean;
  section: SidebarSectionId;
  onOpenChange: (open: boolean) => void;
}

/**
 * A tab's sidebar, at the left of the tab's pane (WA-10): its content follows the tab's section
 * (UX review §4.2), so two panes side by side show two sidebars. Closed, a narrow rail with a
 * button opens it again.
 */
export default function Sidebar({ open, section, onOpenChange }: SidebarProps) {
  const { t } = useTranslation();

  // Closed, the content stays mounted, so a list keeps its place and filter.
  return (
    <>
      {open ? null : (
        <div className="app-sidebar flex shrink-0 flex-col items-center border-r py-2">
          <IconButton onClick={() => { onOpenChange(true); }} label={t("shell.openSidebar")} className="h-8 w-8">
            <Bars3Icon className="h-5 w-5" />
          </IconButton>
        </div>
      )}
      <aside
        className={classNames("app-sidebar flex shrink-0 flex-col border-r", SIDEBAR_WIDTH_CLASS, !open && "hidden")}
        aria-label={t("shell.sidebar")}
        aria-hidden={!open}
        inert={!open}
      >
        <div className="app-surface flex h-12 shrink-0 items-center justify-between border-b px-3">
          <p className="app-title truncate text-sm font-semibold">{t(`sections.${section}`)}</p>
          <IconButton onClick={() => { onOpenChange(false); }} label={t("shell.closeSidebar")} className="h-8 w-8 shrink-0">
            <ChevronLeftIcon className="h-5 w-5" />
          </IconButton>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">
          {section === "sources" ? <SourcesSidebar /> : null}
          {section === "threads" ? <ThreadsSidebar /> : null}
          {section === "workflows" ? <WorkflowsSidebar /> : null}
        </div>
      </aside>
    </>
  );
}
