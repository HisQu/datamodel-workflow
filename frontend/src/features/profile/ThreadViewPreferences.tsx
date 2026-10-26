import { useTranslation } from "react-i18next";
import { setToolCallDisplay, TOOL_CALL_DISPLAYS, useToolCallDisplay } from "../threads/preferences/toolCallDisplay";
import FieldGroup from "../../ui/forms/FieldGroup";
import OptionLabel from "../../ui/forms/OptionLabel";

/** Browser-local Thread display preference, alongside the account (web-app.md WA-4). */
export default function ThreadViewPreferences() {
  const { t } = useTranslation();
  const display = useToolCallDisplay();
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
    </section>
  );
}
