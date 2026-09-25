import React from "react";
import { useTranslation } from "react-i18next";
import {
  FORM_CONTENT_BODY_CLASS,
  FORM_CONTENT_HEADER_CLASS,
  FORM_DIVIDED_LIST_CLASS,
  FORM_DIVIDER_TOP_CLASS,
  FORM_LIST_ITEM_ROW_CLASS,
  FORM_MUTED_TEXT_CLASS,
  FORM_SECTION_HEADING_CLASS,
} from "./ui/formStyles";

interface CQProps {
  competency_questions: string[];
}

const CQ: React.FC<CQProps> = ({ competency_questions }) => {
  const { t } = useTranslation();

  return (
    <div>
      <div className={FORM_CONTENT_HEADER_CLASS}>
        <h3 className={FORM_SECTION_HEADING_CLASS}>{t("cq.title")}</h3>
      </div>

      <div className={FORM_DIVIDER_TOP_CLASS}>
        <div className={FORM_CONTENT_BODY_CLASS}>
          {competency_questions.length === 0 ? (
            <p className={FORM_MUTED_TEXT_CLASS}>{t("cq.empty")}</p>
          ) : (
            <ul className={FORM_DIVIDED_LIST_CLASS}>
              {competency_questions.map((question, index) => (
                <li key={index} className={FORM_LIST_ITEM_ROW_CLASS}>
                  <p className={`flex-1 ${FORM_MUTED_TEXT_CLASS}`}>{question}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
};

export default CQ;
