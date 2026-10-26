import { useTranslation } from "react-i18next";
import { Outlet } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import PageNav from "../../ui/navigation/PageNav";
import GuideLink from "../guide/GuideLink";

/**
 * The profile area (UX-29: one route each): the account, the user's connectors and
 * personal memories. What the installation sets is in Administration (web-app.md WA-8).
 */
export default function ProfileLayout() {
  const { t } = useTranslation();
  return (
    <div className="app-main h-full space-y-5 p-6">
      <PageNav
        label={t("profile.pages.label")}
        pages={[
          { path: appPaths.profile(), label: t("profile.pages.account"), end: true },
          { path: appPaths.profileConnectors(), label: t("profile.pages.connectors") },
          { path: appPaths.profileMemories(), label: t("profile.pages.memories") },
        ]}
        trailing={<GuideLink className="app-nav-item ml-auto px-3 py-1.5 text-sm font-semibold" />}
      />
      <Outlet />
    </div>
  );
}
