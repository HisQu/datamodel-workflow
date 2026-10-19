import { ChevronLeftIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import SourcesSidebar from "../features/sources/sidebar/SourcesSidebar";
import ReviewsSidebar from "../features/reviews/list/ReviewsSidebar";
import ThreadsSidebar from "../features/threads/list/ThreadsSidebar";
import OntologySidebar from "../features/ontology/browse/OntologySidebar";
import DataSidebar from "../features/data/DataSidebar";
import ComingInMilestone from "../milestones/ComingInMilestone";
import type { PlannedFeature } from "../milestones/plannedFeatures";
import IconButton from "../ui/buttons/IconButton";
import { classNames } from "../ui/styles/classNames";
import type { AppSectionId } from "./appSections";
import { SIDEBAR_WIDTH_CLASS } from "./sidebarLayout";

interface SidebarProps {
  open: boolean;
  section: AppSectionId | null;
  onClose: () => void;
}

/** Sections whose sidebar list arrives with a later milestone. */
const PLANNED_SIDEBAR_FEATURE: Record<Exclude<AppSectionId, "sources" | "threads" | "reviews" | "ontology" | "data">, PlannedFeature> = {
  workflows: "workflows",
};

/** The left sidebar. Its content follows the active section (UX review §4.2). */
export default function Sidebar({ open, section, onClose }: SidebarProps) {
  const { t } = useTranslation();

  return (
    <aside
      className={classNames(
        "app-sidebar fixed inset-y-0 left-0 z-40 flex transform flex-col border-r transition-transform duration-300 ease-in-out",
        SIDEBAR_WIDTH_CLASS.sidebar,
        open ? "translate-x-0" : "-translate-x-full",
      )}
      aria-label={t("shell.sidebar")}
      aria-hidden={!open}
      inert={!open}
    >
      <div className="app-surface flex h-16 items-center justify-between border-b px-3">
        <p className="app-title truncate text-sm font-semibold">
          {section === null ? t("app.title") : t(`sections.${section}`)}
        </p>
        <IconButton onClick={onClose} label={t("shell.closeSidebar")} className="h-8 w-8 shrink-0">
          <ChevronLeftIcon className="h-5 w-5" />
        </IconButton>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        {section === "sources" ? <SourcesSidebar /> : null}
        {section === "threads" ? <ThreadsSidebar /> : null}
        {section === "reviews" ? <ReviewsSidebar /> : null}
        {section === "ontology" ? <OntologySidebar /> : null}
        {section === "data" ? <DataSidebar /> : null}
        {section === "workflows" ? (
          <ComingInMilestone feature={PLANNED_SIDEBAR_FEATURE[section]} compact={true} className="app-text-muted px-4 py-4 text-xs" />
        ) : null}
      </div>
    </aside>
  );
}
