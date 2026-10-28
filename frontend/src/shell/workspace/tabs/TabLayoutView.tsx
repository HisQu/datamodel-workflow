import { XMarkIcon } from "@heroicons/react/20/solid";
import { ArrowsPointingInIcon, ArrowsPointingOutIcon, ChevronDoubleRightIcon } from "@heroicons/react/24/outline";
import { Layout, type IIcons, type TabNode } from "flexlayout-react";
import "flexlayout-react/style/light.css";
import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { RouteObject } from "react-router";
import type { WorkspaceController } from "../workspaceController";
import { tabPlace } from "./tabLayout";
import { layoutString } from "./tabLabels";
import TabHost from "./TabHost";

const ICONS: IIcons = {
  close: <XMarkIcon className="h-3.5 w-3.5" aria-hidden="true" />,
  maximize: <ArrowsPointingOutIcon className="h-4 w-4" aria-hidden="true" />,
  restore: <ArrowsPointingInIcon className="h-4 w-4" aria-hidden="true" />,
  more: <ChevronDoubleRightIcon className="h-4 w-4" aria-hidden="true" />,
};

interface TabLayoutViewProps {
  readonly controller: WorkspaceController;
  readonly tabRoutes: readonly RouteObject[];
}

/**
 * The tab groups on screen (F90): FlexLayout draws the tab strips, drop zones, dividers and
 * the keyboard and ARIA behaviour; each tab's content is a `TabHost`. Styled with DMW's
 * tokens (theme/base/workspace-tabs.css).
 */
export default function TabLayoutView({ controller, tabRoutes }: TabLayoutViewProps) {
  const { t } = useTranslation();
  const factory = useCallback(
    (node: TabNode) => {
      const place = tabPlace(node);
      return place === null ? null : <TabHost controller={controller} tabId={node.getId()} route={place.route} tabRoutes={tabRoutes} />;
    },
    [controller, tabRoutes],
  );
  const translate = useCallback((key: string) => layoutString(key, t), [t]);
  return (
    <Layout
      model={controller.model}
      factory={factory}
      onAction={controller.intercept}
      i18nTranslator={translate}
      icons={ICONS}
      invalidateTabContentOnParentRender={false}
    />
  );
}
