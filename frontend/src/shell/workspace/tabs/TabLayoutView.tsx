import { XMarkIcon } from "@heroicons/react/20/solid";
import { ChevronDoubleRightIcon, PlusIcon } from "@heroicons/react/24/outline";
import {
  Actions,
  CLASSES,
  Layout,
  showPopupMenu,
  TabNode,
  type Action,
  type IIcons,
  type Node,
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
import { runOfTab, tabPlace, tabsOf } from "./tabLayout";
import { layoutString, routeIcon, tabLabel } from "./tabLabels";
import TabHost from "./TabHost";
import { keepTabsWhole } from "./wholeTabs";
import { RunTabMark, useRunTabMarks } from "../../../features/threads";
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

/** The layout's own tab at `target`; a tab inside a pane's panel is the page's (a result's Provenance). */
function stripTabAt(target: EventTarget | null): HTMLElement | null {
  const tab = target instanceof Element ? target.closest<HTMLElement>('[role="tab"]') : null;
  return tab?.closest('[role="tabpanel"]') == null ? tab : null;
}
const tabIdOf = (tab: HTMLElement | null): string | null =>
  tab?.querySelector("[data-tab-id]")?.getAttribute("data-tab-id") ?? null;

/**
 * The tab groups on screen (F90): FlexLayout draws the tab strips, drop zones, dividers and
 * the keyboard and ARIA behaviour; each tab's content is a `TabHost`. Styled with DMW's
 * tokens (theme/base/workspace-tabs.css).
 */
export default function TabLayoutView({ controller, tabRoutes }: TabLayoutViewProps) {
  const { t } = useTranslation();
  const { tabProjects, activeProject } = useSyncExternalStore(controller.subscribe, controller.getSnapshot);
  // The Runs' state marks (IM-SHELL), for the project worked in: another project's Runs are not in its list.
  const runs = tabsOf(controller.model).flatMap((tab) => runOfTab(tab) ?? []);
  const marks = useRunTabMarks(activeProject, runs);
  const markOf = (tab: Node | undefined) => (tab instanceof TabNode ? marks.get(runOfTab(tab) ?? "") : undefined);
  const { projects, believed } = useProjectList();
  const projectName = (projectId: string | null) =>
    projectId === null || projects.status !== "loaded"
      ? null
      : (projects.value.find((project) => project.projectId === projectId)?.name ?? null);
  // The hint holds which tab it is about, never its text: a refusal that arrives while it shows renames it too.
  const tooltip = useAnchoredTooltip<TabHint>();
  const hintOf = ({ tabId, withProject }: TabHint) => {
    const tab = controller.model.getNodeById(tabId);
    const mark = markOf(tab);
    const name = tabLabel(tab, believed, t);
    const title = mark === undefined ? name : `${name} · ${t(`threads.status.${mark.word}.label`)}`;
    // Two projects in two tabs (Q-37): the hover names each tab's project; the title names what it shows.
    const inProject = withProject ? projectName(tabProjects[tabId] ?? null) : null;
    return inProject === null ? title : `${title} · ${t("shell.tabs.inProject", { project: inProject })}`;
  };
  // The overflow menu draws its rows once, in a React root of its own: one open while a tab's name changes (its
  // project refused) closes, outside React's commit, and opened again names each tab anew. A hidden tab is chosen
  // here and dragged from the strip: only the library's own menu can end a drag it starts.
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
      // The library keeps the button's state only for its own menu.
      trigger.setAttribute("aria-expanded", "true");
      hideOverflow.current = showPopupMenu({
        anchor: trigger,
        ...(layout === null ? {} : { container: layout }),
        returnFocusTo: trigger,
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
          trigger.setAttribute("aria-expanded", "false");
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
  // A press on another group's hidden tab first makes that group the one worked in, with the tab it shows; the click
  // that follows selects the tab pressed. The person works in that one alone, so the first step is left out.
  const pressesHiddenTab = useRef(false);
  const onAction = useCallback(
    (action: Action) =>
      pressesHiddenTab.current && action.type === Actions.SET_ACTIVE_TABSET ? undefined : controller.intercept(action),
    [controller],
  );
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
          if (root == null) return;
          const focusTab = (event: FocusEvent) => {
            const tab = stripTabAt(event.target);
            const tabId = tabIdOf(tab);
            if (tab === null || tab !== event.target || tabId === null) return;
            const focus = tooltip.focusProps({ tabId, withProject: false });
            tab.setAttribute("data-tooltip-owner", focus["data-tooltip-owner"]);
            focus.onFocus({ currentTarget: tab });
          };
          const blurTab = tooltip.focusProps({ tabId: "", withProject: false }).onBlur;
          const press = (event: PointerEvent) => {
            pressesHiddenTab.current = stripTabAt(event.target)?.getAttribute("aria-selected") === "false";
          };
          const release = () => {
            pressesHiddenTab.current = false;
          };
          // The library's own key would move the focus to the next tab at once: here it waits until the tab closed, and
          // goes to the tab that shows then.
          const closeByKey = (event: KeyboardEvent) => {
            const tabId = tabIdOf(stripTabAt(event.target));
            if (tabId === null || event.key !== "Delete" || !event.ctrlKey) return;
            if (event.shiftKey || event.altKey || event.metaKey) return;
            event.preventDefault();
            event.stopPropagation();
            // Held, the key would go on through every tab, and through each inbox that replaces the last one.
            if (event.repeat) return;
            controller.close(tabId, () => {
              requestAnimationFrame(() => {
                const shown = `[role="tab"] [data-tab-id="${controller.getSnapshot().activeTab}"]`;
                stripTabAt(root.querySelector(shown))?.focus();
              });
            });
          };
          root.addEventListener("pointerdown", press, { capture: true });
          window.addEventListener("pointerup", release);
          window.addEventListener("pointercancel", release);
          window.addEventListener("blur", release);
          root.addEventListener("keydown", closeByKey);
          root.addEventListener("focusin", focusTab);
          root.addEventListener("focusout", blurTab);
          const stopFitting = keepTabsWhole(root, controller.model);
          return () => {
            stopFitting();
            root.removeEventListener("pointerdown", press, { capture: true });
            window.removeEventListener("pointerup", release);
            window.removeEventListener("pointercancel", release);
            window.removeEventListener("blur", release);
            root.removeEventListener("keydown", closeByKey);
            root.removeEventListener("focusin", focusTab);
            root.removeEventListener("focusout", blurTab);
          };
        }}
        model={controller.model}
        factory={factory}
        onAction={onAction}
        onContextMenu={showTabMenu}
        onShowOverflowMenu={showOverflow}
        i18nTranslator={translate}
        icons={ICONS}
        onRenderTab={(node, values) => {
          const Icon = routeIcon(tabPlace(node)?.route ?? "");
          const title = tabLabel(node, believed, t);
          // The library names the tab to screen readers and in its overflow menu by `name`, which its types leave out.
          const mark = markOf(node);
          Object.assign(values, {
            name: mark === undefined ? title : `${title}, ${t(`threads.status.${mark.word}.label`)}`,
          });
          values.leading = <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />;
          values.content = (
            <span
              className="flex min-w-0 items-center gap-1.5"
              data-tab-id={node.getId()}
              {...tooltip.hoverProps({ tabId: node.getId(), withProject: true })}
            >
              {mark === undefined ? null : <RunTabMark label={mark} />}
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
