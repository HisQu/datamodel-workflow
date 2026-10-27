import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import OptionLabel from "../../ui/forms/OptionLabel";
import { changePreferences, useUserPreferences } from "./preferences/userPreferences";

/** Whether help opens in its own tab (the default), kept with the account (web-app.md WA-6). */
export default function HelpViewPreferences() {
  const { t } = useTranslation();
  const { preferences, saving, status, error } = useUserPreferences();
  return (
    <section className="mt-6 space-y-3">
      <h2 className="app-title text-base font-semibold">{t("profile.helpView.title")}</h2>
      <OptionLabel align="start">
        <input
          type="checkbox"
          checked={preferences.openHelpInNewTab}
          disabled={saving || status === "loading"}
          onChange={(event) => { void changePreferences({ openHelpInNewTab: event.target.checked }); }}
          className="mt-1"
        />
        <span>
          <span className="app-text">{t("profile.helpView.newTab")}</span>
          <span className="app-text-muted block text-xs">{t("profile.helpView.newTabDescription")}</span>
        </span>
      </OptionLabel>
      <p className="app-help-text text-xs">{t("profile.workflowView.saved")}</p>
      {error === null ? null : <ErrorNotice error={error} compact={true} />}
    </section>
  );
}
