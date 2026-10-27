import { useTranslation } from "react-i18next";
import { setSidebarLayout, SIDEBAR_LAYOUTS, useSidebarLayout } from "../../../shell/workspace";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";

/** Personal preferences › sidebars in split view (F34, WA-10, interpretation I-6). */
export default function SidebarLayoutPreferences() {
  const { t } = useTranslation();
  const layout = useSidebarLayout();
  return (
    <section className="mt-6 space-y-3">
      <FieldGroup legend={t("profile.sidebarLayout.legend")} className="space-y-2">
        {SIDEBAR_LAYOUTS.map((option) => (
          <OptionLabel key={option} align="start">
            <input type="radio" name="sidebarLayout" value={option} checked={layout === option} onChange={() => { setSidebarLayout(option); }} className="mt-1" />
            <span>
              <span className="app-text">{t(`profile.sidebarLayout.${option}`)}</span>
              <span className="app-text-muted block text-xs">{t(`profile.sidebarLayout.${option}Description`)}</span>
            </span>
          </OptionLabel>
        ))}
      </FieldGroup>
      <p className="app-text-muted text-xs">{t("profile.sidebarLayout.saved")}</p>
    </section>
  );
}
