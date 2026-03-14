import React from "react";
import { useTranslation } from "react-i18next";

interface TextFieldProps {
  text: string;
}

const TextField: React.FC<TextFieldProps> = ({ text }) => {
  const { t } = useTranslation();

  return (
    <div>
      <div className="px-4 sm:px-0">
        <h3 className="app-title text-base font-semibold">{t("textField.title")}</h3>
      </div>

      <div className="app-divider-top mt-6">
        <div className="px-4 py-6 sm:px-0">
          <p className="app-text-muted text-sm">{text}</p>
        </div>
      </div>
    </div>
  );
};

export default TextField;
