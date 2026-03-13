import React from "react";
import { useTranslation } from "react-i18next";

interface CurationInfoProps {
  date: string;
  curator: string;
}

const CurationInfo: React.FC<CurationInfoProps> = ({ date, curator }) => {
  const { t, i18n } = useTranslation();

  return (
    <div className="mt-4 rounded-lg bg-gray-50 p-4">
      <h4 className="text-sm font-medium text-gray-900">{t("curation.title")}</h4>
      <div className="mt-2 text-sm text-gray-500">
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
