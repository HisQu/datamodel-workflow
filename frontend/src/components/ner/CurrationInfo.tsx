import React from "react";
import { useTranslation } from "react-i18next";

interface CurationInfoProps {
  date: string;
  curator: string;
}

const CurationInfo: React.FC<CurationInfoProps> = ({ date, curator }) => {
  const { t, i18n } = useTranslation();

  return (
    <div className="app-card-muted mt-4 p-4">
      <h4 className="app-title text-sm font-medium">{t("curation.title")}</h4>
      <div className="app-text-muted mt-2 text-sm">
        <p>{t("curation.by", { curator })}</p>
        <p>
          {t("curation.on", {
            date: new Date(date).toLocaleDateString(i18n.language === "en" ? "en-US" : "de-DE"),
          })}
        </p>
      </div>
    </div>
  );
};

export default CurationInfo;
