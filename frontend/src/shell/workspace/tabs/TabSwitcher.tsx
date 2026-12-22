import { ChevronDownIcon, XMarkIcon } from "@heroicons/react/20/solid";
import { useTranslation } from "react-i18next";
import TopbarControl from "../../../ui/buttons/TopbarControl";
import MenuButton from "../../../ui/overlays/MenuButton";
import type { WorkspaceController } from "../workspaceController";
import { useProjectList } from "../../../projects/projectContext";
import { tabLabel } from "./tabLabels";

/**
 * Below 1024 px one group shows, at full width (WA-10); this lists every open tab, so any of
 * them is one choice away, and closes one with its ×.
 */
export default function TabSwitcher({ controller }: { controller: WorkspaceController }) {
  const { t } = useTranslation();
  const { believed } = useProjectList();
  const tabs = controller.listTabs();
  const items = tabs.map((tab) => {
    const label = tabLabel(controller.model.getNodeById(tab.id), believed, t);
    return {
      id: tab.id,
      label,
      className: tab.active ? "font-semibold" : undefined,
      // The strip cuts a long title on a phone; here it shows whole (visual review of 25 Nov).
      wrap: true,
      action: {
        kind: "select" as const,
        onSelect: () => {
          controller.selectTab(tab.id);
        },
      },
      rowAction: {
        id: `close-${tab.id}`,
        label: t("shell.tabs.closeNamed", { name: label }),
        icon: <XMarkIcon className="h-4 w-4" aria-hidden="true" />,
        onSelect: () => {
          controller.close(tab.id);
        },
      },
    };
  });
  return (
    <MenuButton
      align="right"
      width="md"
      sections={[{ id: "tabs", items }]}
      renderTrigger={(trigger) => (
        <TopbarControl {...trigger} className="app-topbar-view-button">
          {/* On a phone the count alone; its words stay for screen readers. */}
          <span aria-hidden="true" className="sm:hidden">
            {tabs.length}
          </span>
          <span className="max-sm:sr-only">{t("shell.tabs.count", { count: tabs.length })}</span>
          <ChevronDownIcon className="h-4 w-4" aria-hidden="true" />
        </TopbarControl>
      )}
    />
  );
}
