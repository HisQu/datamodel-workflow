import React, { useEffect, useState } from "react";
import { PlusIcon, TrashIcon, ArrowDownTrayIcon } from "@heroicons/react/20/solid";
import { useTranslation } from "react-i18next";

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
      <div className="px-4 sm:px-0">
        <h3 className="text-base font-semibold text-gray-900">{t("cq.title")}</h3>
        <button
          type="button"
          onClick={() => console.log("Load from CQ Manager, to be implemented")}
          className="mt-3 inline-flex items-center gap-1 rounded-md border border-blue-300 bg-blue-50 px-3 py-1.5 text-sm font-medium text-blue-700 shadow-sm hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
        >
          <ArrowDownTrayIcon className="h-4 w-4" />
          {t("cq.loadQuestions")}
        </button>
      </div>

      <div className="mt-6 border-t border-gray-100">
        {updateMessage && (
          <div
            className={`mt-3 rounded-md p-3 ${
              updateMessage.type === "success"
                ? "bg-green-50 text-green-700"
                : "bg-red-50 text-red-700"
            }`}
          >
            {updateMessage.message}
          </div>
        )}

        <div className="px-4 py-6 sm:px-0">
          <ul className="divide-y divide-gray-100">
            {questions.map((cq, index) => (
              <li key={index} className="flex justify-between py-4">
                <p className="text-sm text-gray-500">{cq}</p>
                <button
                  onClick={() => handleRemoveQuestion(index)}
                  className="ml-2 text-gray-400 transition-colors hover:text-red-500"
                  title={t("cq.removeQuestionTitle")}
                  disabled={isUpdating}
                >
                  <TrashIcon className="h-5 w-5" />
                </button>
              </li>
            ))}
          </ul>

          <form onSubmit={handleAddQuestion} className="mt-6 flex">
            <input
              type="text"
              value={newQuestion}
              onChange={(e) => setNewQuestion(e.target.value)}
              placeholder={t("cq.newQuestionPlaceholder")}
              className="flex-1 rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              disabled={isUpdating}
            />
            <button
              type="submit"
              className="ml-3 inline-flex items-center gap-1 rounded-md bg-indigo-600 px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:bg-indigo-300"
              disabled={isUpdating || newQuestion.trim() === ""}
            >
              {isUpdating ? (
                <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24">
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                  ></circle>
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                  ></path>
                </svg>
              ) : (
                <PlusIcon className="h-4 w-4" />
              )}
              {t("cq.add")}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};

export default CQ;
