import React from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useUserSecrets } from "../../hooks/useUserSecrets";
import { FORM_HELP_TEXT_CLASS } from "../ui/formStyles";

export default function MissingApiKeyHint() {
  const { t } = useTranslation();
  const { secrets, loading } = useUserSecrets();

  if (loading || secrets.length > 0) {
    return null;
  }

  return (
    <p className={FORM_HELP_TEXT_CLASS}>
      {t("profile.apiKeys.missingForGeneration")} {" "}
      <Link to="/app/profile" className="app-link">
        {t("profile.apiKeys.openProfile")}
      </Link>
    </p>
  );
}
