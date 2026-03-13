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
        <h3 className="text-base font-semibold text-gray-900">{t("textField.title")}</h3>
      </div>

      <div className="mt-6 border-t border-gray-100">
        <div className="px-4 py-6 sm:px-0">
          <p className="text-sm text-gray-500">{text}</p>
        </div>
      </div>
    </div>
  );
};

export default TextField;
