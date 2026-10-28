import { useTranslation } from "react-i18next";
import { AUTO_SETTLE_CHOICES } from "../../api/userPreferencesApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { setToolCallDisplay, TOOL_CALL_DISPLAYS, useToolCallDisplay } from "../threads/preferences/toolCallDisplay";
import FieldGroup from "../../ui/forms/FieldGroup";
import OptionLabel from "../../ui/forms/OptionLabel";
import { changePreferences, useUserPreferences } from "./preferences/userPreferences";

/**
 * Thread settings: the browser-local tool-call display (web-app.md WA-4), and the account's
 * auto-settle time (F69, T3 Code's "Auto-settle inactive threads"), fixed choices only.
 */
export default function ThreadViewPreferences() {
  const { t } = useTranslation();
  const display = useToolCallDisplay();
  const { preferences, saving, status, error } = useUserPreferences();
  return (
    <section className="mt-6 space-y-3">
      <h2 className="app-title text-base font-semibold">{t("profile.threadView.title")}</h2>
      <FieldGroup legend={t("profile.threadView.toolCalls")} className="space-y-2">
        {TOOL_CALL_DISPLAYS.map((option) => (
          <OptionLabel key={option} align="start">
            <input type="radio" name="toolCallDisplay" value={option} checked={display === option} onChange={() => { setToolCallDisplay(option); }} className="mt-1" />
            <span><span className="app-text">{t(`profile.threadView.${option}`)}</span><span className="app-text-muted block text-xs">{t(`profile.threadView.${option}Description`)}</span></span>
          </OptionLabel>
        ))}
      </FieldGroup>
      <FieldGroup legend={t("profile.threadView.autoSettle")} className="flex flex-wrap gap-x-4 gap-y-1" disabled={saving || status === "loading"}>
        {AUTO_SETTLE_CHOICES.map((choice) => (
          <OptionLabel key={choice}>
            <input type="radio" name="autoSettleAfter" value={choice} checked={preferences.autoSettleAfter === choice} onChange={() => { void changePreferences({ autoSettleAfter: choice }); }} />
            <span className="app-text">{t(`profile.threadView.autoSettleChoices.${choice}`)}</span>
          </OptionLabel>
        ))}
      </FieldGroup>
      {error === null ? null : <ErrorNotice error={error} compact={true} />}
    </section>
  );
}
