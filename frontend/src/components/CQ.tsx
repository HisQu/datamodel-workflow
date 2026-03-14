import React, { useEffect, useState } from "react";
import { PlusIcon, TrashIcon, ArrowDownTrayIcon } from "@heroicons/react/20/solid";
import { useTranslation } from "react-i18next";
import AppButton from "./ui/AppButton";
import IconButton from "./ui/IconButton";
import SpinnerIcon from "./ui/SpinnerIcon";
import StatusMessage from "./ui/StatusMessage";
import {
  FORM_CONTENT_BODY_CLASS,
  FORM_CONTENT_HEADER_CLASS,
  FORM_CONTROL_CLASS,
  FORM_DIVIDED_LIST_CLASS,
  FORM_DIVIDER_TOP_CLASS,
  FORM_INLINE_ACTION_ROW_CLASS,
  FORM_LIST_ITEM_ROW_CLASS,
  FORM_MUTED_TEXT_CLASS,
  FORM_SECTION_HEADING_CLASS,
} from "./ui/formStyles";

interface CQProps {
  competency_questions: string[];
  regestId?: string;
}

const CQ: React.FC<CQProps> = ({ competency_questions, regestId }) => {
  const { t } = useTranslation();
  const [questions, setQuestions] = useState<string[]>(competency_questions);
  const [newQuestion, setNewQuestion] = useState<string>("");
  const [isUpdating, setIsUpdating] = useState<boolean>(false);
  const [updateMessage, setUpdateMessage] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);

  useEffect(() => {
    setQuestions(competency_questions);
  }, [competency_questions]);

  const handleRemoveQuestion = async (index: number) => {
    const updatedQuestions = [...questions];
    updatedQuestions.splice(index, 1);
    setQuestions(updatedQuestions);
    await updateCompetencyQuestions(updatedQuestions);
  };

  const handleAddQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newQuestion.trim() !== "") {
      const updatedQuestions = [...questions, newQuestion];
      setQuestions(updatedQuestions);
      setNewQuestion("");
      await updateCompetencyQuestions(updatedQuestions);
    }
  };

  const updateCompetencyQuestions = async (updatedQuestions: string[]) => {
    if (!regestId) {
      setUpdateMessage({
        type: "error",
        message: t("cq.errorNoRegestId"),
      });
      return;
    }

    setIsUpdating(true);
    try {
      const dataToSend = {
        competency_questions: updatedQuestions,
      };

      const response = await fetch(`/api/regests/update/${regestId}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(dataToSend),
      });

      const result = await response.json();
      if (response.ok) {
        setUpdateMessage({
          type: "success",
          message: t("cq.updatedSuccess"),
        });
        setTimeout(() => setUpdateMessage(null), 3000);
      } else {
        setUpdateMessage({
          type: "error",
          message: t("cq.updatedError", {
            error: result.error || t("cq.updatedErrorFallback"),
          }),
        });
      }
    } catch (error) {
      setUpdateMessage({
        type: "error",
        message: t("cq.updatedError", {
          error: error instanceof Error ? error.message : t("cq.unknownError"),
        }),
      });
    } finally {
      setIsUpdating(false);
    }
  };

  return (
    <div>
      <div className={FORM_CONTENT_HEADER_CLASS}>
        <h3 className={FORM_SECTION_HEADING_CLASS}>{t("cq.title")}</h3>
        <AppButton
          type="button"
          onClick={() => console.log("Load from CQ Manager, to be implemented")}
          variant="secondary"
          size="sm"
          className="mt-3"
        >
          <ArrowDownTrayIcon className="h-4 w-4" />
          {t("cq.loadQuestions")}
        </AppButton>
      </div>

      <div className={FORM_DIVIDER_TOP_CLASS}>
        {updateMessage && (
          <StatusMessage tone={updateMessage.type === "success" ? "success" : "error"} className="mt-3">
            {updateMessage.message}
          </StatusMessage>
        )}

        <div className={FORM_CONTENT_BODY_CLASS}>
          <ul className={FORM_DIVIDED_LIST_CLASS}>
            {questions.map((cq, index) => (
              <li key={index} className={FORM_LIST_ITEM_ROW_CLASS}>
                <p className={`flex-1 ${FORM_MUTED_TEXT_CLASS}`}>{cq}</p>
                <IconButton
                  onClick={() => handleRemoveQuestion(index)}
                  className="app-action-link-danger"
                  title={t("cq.removeQuestionTitle")}
                  label={t("cq.removeQuestionTitle")}
                  disabled={isUpdating}
                >
                  <TrashIcon className="h-5 w-5" />
                </IconButton>
              </li>
            ))}
          </ul>

          <form onSubmit={handleAddQuestion} className={FORM_INLINE_ACTION_ROW_CLASS}>
            <input
              type="text"
              value={newQuestion}
              onChange={(e) => setNewQuestion(e.target.value)}
              placeholder={t("cq.newQuestionPlaceholder")}
              className={`flex-1 ${FORM_CONTROL_CLASS}`}
              disabled={isUpdating}
            />
            <AppButton
              type="submit"
              variant="primary"
              disabled={isUpdating || newQuestion.trim() === ""}
            >
              {isUpdating ? (
                <SpinnerIcon />
              ) : (
                <PlusIcon className="h-4 w-4" />
              )}
              {t("cq.add")}
            </AppButton>
          </form>
        </div>
      </div>
    </div>
  );
};

export default CQ;
