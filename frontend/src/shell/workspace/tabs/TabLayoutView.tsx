import { XMarkIcon } from "@heroicons/react/20/solid";
import { ChevronDoubleRightIcon, PlusIcon } from "@heroicons/react/24/outline";
import {
  CLASSES,
  Layout,
  showPopupMenu,
  TabNode,
  type IIcons,
  type ILayoutApi,
  type NodeMouseEvent,
  type ShowOverflowMenuCallback,
} from "flexlayout-react";
import "flexlayout-react/style/light.css";
import { useCallback, useEffect, useRef, useSyncExternalStore } from "react";
import { useTranslation } from "react-i18next";
import type { WorkspaceController } from "../workspaceController";
import type { TabRoutes } from "../workspaceTypes";
import { newTabAddress } from "../../../shared/routing/appPaths";
import IconButton from "../../../ui/buttons/IconButton";
import AnchoredTooltip from "../../../ui/overlays/AnchoredTooltip";
import { useAnchoredTooltip } from "../../../ui/overlays/useAnchoredTooltip";
import { tabPlace, tabsOf } from "./tabLayout";
import { layoutString, routeIcon, tabLabel } from "./tabLabels";
import TabHost from "./TabHost";
import { keepTabsWhole } from "./wholeTabs";
import { useProjectList } from "../../../projects/projectContext";

const ICONS: IIcons = {
  close: <XMarkIcon className="h-3.5 w-3.5" aria-hidden="true" />,
  more: <ChevronDoubleRightIcon className="h-4 w-4" aria-hidden="true" />,
};

/** What a tab's hint is about: the tab, and whether it names the tab's project too (on hover). */
interface TabHint {
  readonly tabId: string;
  readonly withProject: boolean;
}

interface TabLayoutViewProps {
  readonly controller: WorkspaceController;
  readonly tabRoutes: TabRoutes;
}

/**
 * The tab groups on screen (F90): FlexLayout draws the tab strips, drop zones, dividers and
 * the keyboard and ARIA behaviour; each tab's content is a `TabHost`. Styled with DMW's
 * tokens (theme/base/workspace-tabs.css).
 */
export default function TabLayoutView({ controller, tabRoutes }: TabLayoutViewProps) {
  const { t } = useTranslation();
  const { tabProjects } = useSyncExternalStore(controller.subscribe, controller.getSnapshot);
  const { projects, believed } = useProjectList();
  const projectName = (projectId: string | null) =>
    projectId === null || projects.status !== "loaded"
      ? null
      : (projects.value.find((project) => project.projectId === projectId)?.name ?? null);
  // The hint holds which tab it is about, never its text: a refusal that arrives while it shows renames it too.
  const tooltip = useAnchoredTooltip<TabHint>();
  const hintOf = ({ tabId, withProject }: TabHint) => {
    const title = tabLabel(controller.model.getNodeById(tabId), believed, t);
    // Two projects in two tabs (Q-37): the hover names each tab's project; the title names what it shows.
    const inProject = withProject ? projectName(tabProjects[tabId] ?? null) : null;
    return inProject === null ? title : `${title} · ${t("shell.tabs.inProject", { project: inProject })}`;
  };
  // The overflow menu draws its rows once, in a React root of its own: one open while a tab's name changes (its
  // project refused) closes, outside React's commit, and opened again names each tab anew.
  const layoutApi = useRef<ILayoutApi | null>(null);
  const hideOverflow = useRef<(() => void) | null>(null);
  const names = tabsOf(controller.model)
    .map((tab) => tabLabel(tab, believed, t))
    .join("\n");
  useEffect(() => {
    const hide = hideOverflow.current;
    // Its root unmounts synchronously: after this commit, not inside it.
    if (hide !== null) queueMicrotask(hide);
  }, [names]);
  useEffect(
    () => () => {
      const hide = hideOverflow.current;
      if (hide !== null) queueMicrotask(hide);
    },
    [],
  );
  const showOverflow = useCallback<ShowOverflowMenuCallback>(
    (_, event, hidden, onSelect) => {
      hideOverflow.current?.();
      const trigger = event.currentTarget;
      const layout = trigger.closest<HTMLElement>(".flexlayout__layout");
      hideOverflow.current = showPopupMenu({
        anchor: trigger,
        ...(layout === null ? {} : { container: layout }),
        title: t("shell.tabs.more"),
        items: hidden.map(({ node }) => ({ key: node.getId() })),
        renderItem: (item, index, api) => {
          const node = hidden[index]?.node;
          if (node === undefined) return null;
          const Icon = routeIcon(tabPlace(node)?.route ?? "");
          const selected = node.isSelected() ? ` ${CLASSES.FLEXLAYOUT__POPUP_MENU_ITEM__SELECTED}` : "";
          return (
            <div
              key={item.key}
              role="menuitem"
              tabIndex={-1}
              className={`${CLASSES.FLEXLAYOUT__POPUP_MENU_ITEM}${selected} flex items-center gap-1.5`}
              onClick={(click) => {
                api.select();
                click.stopPropagation();
              }}
              // A hidden tab is dragged out of the menu as from the strip.
              draggable
              onDragStart={(drag) => {
                drag.stopPropagation();
                layoutApi.current?.moveTabWithDragAndDrop(drag.nativeEvent, node);
              }}
              onDragEnd={api.close}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {tabLabel(node, believed, t)}
            </div>
          );
        },
        onSelect: (item) => {
          const chosen = hidden.find(({ node }) => node.getId() === item.key);
          if (chosen !== undefined) onSelect(chosen);
        },
        onClose: () => {
          hideOverflow.current = null;
        },
      });
    },
    [believed, t],
  );
  const factory = useCallback(
    (node: TabNode) => {
      const place = tabPlace(node);
      return place === null ? null : <TabHost controller={controller} tabId={node.getId()} tabRoutes={tabRoutes} />;
    },
    [controller, tabRoutes],
  );
  const translate = useCallback((key: string) => layoutString(key, t), [t]);
  // The tab menu, on a right click or Shift+F10 on a tab (Design B, §6).
  const showTabMenu = useCallback<NodeMouseEvent>(
    (node, event) => {
      if (!(node instanceof TabNode)) return;
      event.preventDefault();
      const id = node.getId();
      // Inside the layout, so the menu takes the layout's theme.
      const layout = event.currentTarget.closest<HTMLElement>(".flexlayout__layout");
      showPopupMenu({
        anchor: { x: event.clientX, y: event.clientY },
        ...(layout === null ? {} : { container: layout }),
        onClose: () => undefined,
        items: [
          {
            key: "beside",
            label: t("shell.tabs.moveBeside"),
            onSelect: () => {
              controller.moveBeside(id);
            },
          },
          { type: "divider", key: "divider" },
          {
            key: "close",
            label: t("shell.tabs.close"),
            onSelect: () => {
              controller.close(id);
            },
          },
          {
            key: "closeOthers",
            label: t("shell.tabs.closeOthers"),
            onSelect: () => {
              controller.closeOthers(id);
            },
          },
        ],
      });
    },
    [controller, t],
  );
  return (
    <>
      <Layout
        ref={(layout) => {
          const root = layout?.getRootDiv();
          layoutApi.current = layout;
          if (root == null) return;
          const focusTab = (event: FocusEvent) => {
            // The layout's own tabs only: a tab inside a pane's panel is the page's (a result's Provenance).
            if (
              !(event.target instanceof HTMLElement) ||
              !event.target.matches('[role="tab"]') ||
              event.target.closest('[role="tabpanel"]') !== null
            )
              return;
            const tabId = event.target.querySelector("[data-tab-id]")?.getAttribute("data-tab-id");
            if (tabId == null) return;
            const focus = tooltip.focusProps({ tabId, withProject: false });
            event.target.setAttribute("data-tooltip-owner", focus["data-tooltip-owner"]);
            focus.onFocus({ currentTarget: event.target });
          };
          const blurTab = tooltip.focusProps({ tabId: "", withProject: false }).onBlur;
          root.addEventListener("focusin", focusTab);
          root.addEventListener("focusout", blurTab);
          const stopFitting = keepTabsWhole(root, controller.model);
          return () => {
            stopFitting();
            root.removeEventListener("focusin", focusTab);
            root.removeEventListener("focusout", blurTab);
          };
        }}
        model={controller.model}
        factory={factory}
        onAction={controller.intercept}
        onContextMenu={showTabMenu}
        onShowOverflowMenu={showOverflow}
        i18nTranslator={translate}
        icons={ICONS}
        onRenderTab={(node, values) => {
          const Icon = routeIcon(tabPlace(node)?.route ?? "");
          const title = tabLabel(node, believed, t);
          // The library names the tab to screen readers and in its overflow menu by `name`, which its types leave out.
          Object.assign(values, { name: title });
          values.leading = <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />;
          values.content = (
            <span
              className="flex min-w-0 items-center gap-1.5"
              data-tab-id={node.getId()}
              {...tooltip.hoverProps({ tabId: node.getId(), withProject: true })}
            >
              <span className="truncate">{title}</span>
            </span>
          );
        }}
        onRenderTabSet={(group, values) => {
          const from = group.getSelectedNode();
          if (!(from instanceof TabNode)) return;
          // In the button bar, which follows the tab row (workspace-tabs.css): + and x sit right after the last tab, and
          // stay in view when the tabs fill the strip (Johannes, 30 Nov 14:47). The hidden-tabs count comes after them.
          values.buttons.push(
            <div key="new-tab" className="app-tab-strip-buttons flex items-center">
              <IconButton
                label={t("shell.tabs.newTab")}
                onClick={() => {
                  controller.open(from.getId(), newTabAddress(tabProjects[from.getId()] ?? null), "newTab");
                }}
              >
                <PlusIcon className="h-4 w-4" aria-hidden="true" />
              </IconButton>
              <IconButton
                label={t("shell.tabs.closePane")}
                title={t("shell.tabs.closePane")}
                onClick={() => {
                  controller.closePane(group.getId());
                }}
              >
                <XMarkIcon className="h-4 w-4" aria-hidden="true" />
              </IconButton>
            </div>,
          );
          values.overflowPosition = values.buttons.length;
        }}
        invalidateTabContentOnParentRender={false}
      />
      {/* A tab's hover card sits under its whole strip: every row of tabs and the strip's buttons stay visible. */}
      {tooltip.shown === null ? null : (
        <AnchoredTooltip
          anchor={tooltip.shown.anchor}
          clearOf={tooltip.shown.anchor.closest(".flexlayout__tabset_tabbar_outer")}
        >
          {hintOf(tooltip.shown.content)}
        </AnchoredTooltip>
      )}
    </>
  );
}
