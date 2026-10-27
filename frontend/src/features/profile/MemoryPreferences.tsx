import { useTranslation } from "react-i18next";
import { PERSONAL_MEMORY_POLICIES } from "../../api/userPreferencesApi";
import ErrorNotice from "../../errors/ErrorNotice";
import FieldGroup from "../../ui/forms/FieldGroup";
import OptionLabel from "../../ui/forms/OptionLabel";
import { changePreferences, useUserPreferences } from "./preferences/userPreferences";

/**
 * The person's own memory settings, in their user settings (ADR-0031 D5; Johannes: "we can
 * give permissions for it in user settings"): what becomes of a memory their agents save for
 * them alone. Kept with the account, in every project.
 */
export default function MemoryPreferences() {
  const { t } = useTranslation();
  const { preferences, saving, status, error } = useUserPreferences();
  return (
    <section className="mt-6 space-y-3">
      <h2 className="app-title text-base font-semibold">{t("profile.memories.title")}</h2>
      <FieldGroup legend={t("profile.memories.personalPolicy")} className="space-y-2" disabled={saving || status === "loading"}>
        {PERSONAL_MEMORY_POLICIES.map((policy) => (
          <OptionLabel key={policy} align="start">
            <input
              type="radio"
              name="personalMemoryPolicy"
              value={policy}
              checked={preferences.personalMemoryPolicy === policy}
              onChange={() => { void changePreferences({ personalMemoryPolicy: policy }); }}
              className="mt-1"
            />
            <span>
              <span className="app-text">{t(`profile.memories.policies.${policy}`)}</span>
              <span className="app-text-muted block text-xs">{t(`profile.memories.policyHelp.${policy}`)}</span>
            </span>
          </OptionLabel>
        ))}
      </FieldGroup>
      <p className="app-help-text text-xs">{t("profile.memories.saved")}</p>
      {error === null ? null : <ErrorNotice error={error} compact={true} />}
    </section>
  );
}
