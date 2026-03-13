import React, { useState } from "react";
import { XMarkIcon, InformationCircleIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { calculateNextVersion, formatVersionWithPrefix } from "../utils/versionUtils";

interface VersionBumpDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (versionType: "major" | "minor" | "patch", commitMessage: string) => void;
  currentVersion?: string;
}

const VersionBumpDialog: React.FC<VersionBumpDialogProps> = ({
  isOpen,
  onClose,
  onSubmit,
  currentVersion = "v1.0.0",
}) => {
  const { t } = useTranslation();
  const [selectedVersionType, setSelectedVersionType] = useState<"major" | "minor" | "patch">("patch");
  const [commitMessage, setCommitMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const nextVersion = formatVersionWithPrefix(
    calculateNextVersion(currentVersion, selectedVersionType)
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!commitMessage.trim()) return;

    setIsSubmitting(true);
    try {
      await onSubmit(selectedVersionType, commitMessage.trim());
      setCommitMessage("");
      setSelectedVersionType("patch");
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  const options = [
    {
      value: "patch" as const,
      label: t("versionBump.type.patch"),
      description: t("versionBump.typeDesc.patch"),
      example: t("versionBump.examplePlaceholder"),
    },
    {
      value: "minor" as const,
      label: t("versionBump.type.minor"),
      description: t("versionBump.typeDesc.minor"),
      example: t("versionBump.examplePlaceholder"),
    },
    {
      value: "major" as const,
      label: t("versionBump.type.major"),
      description: t("versionBump.typeDesc.major"),
      example: t("versionBump.examplePlaceholder"),
    },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="w-full max-w-md rounded-lg bg-white shadow-lg">
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
          <h2 className="text-lg font-semibold text-gray-900">{t("versionBump.title")}</h2>
          <button onClick={onClose} className="rounded-md p-2 text-gray-400 hover:text-gray-500">
            <XMarkIcon className="h-6 w-6" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="px-6 py-4">
          <div className="space-y-4">
            <div>
              <p className="text-sm text-gray-600">
                {t("versionBump.currentVersion")} <span className="font-medium">{currentVersion}</span>
              </p>
              <p className="text-sm text-gray-600">
                {t("versionBump.nextVersion")} <span className="font-medium text-blue-600">{nextVersion}</span>
              </p>
            </div>

            <div>
              <label className="mb-3 block text-sm font-medium text-gray-900">
                {t("versionBump.changeType")}
              </label>
              <div className="space-y-2">
                {options.map((option) => (
                  <div key={option.value} className="group relative">
                    <label className="flex cursor-pointer items-center space-x-3 rounded-md border p-3 hover:bg-gray-50">
                      <input
                        type="radio"
                        name="versionType"
                        value={option.value}
                        checked={selectedVersionType === option.value}
                        onChange={(e) =>
                          setSelectedVersionType(e.target.value as "major" | "minor" | "patch")
                        }
                        className="h-4 w-4 border-gray-300 text-blue-600 focus:ring-blue-500"
                      />
                      <div className="flex-1">
                        <div className="flex items-center space-x-2">
                          <span className="font-medium text-gray-900">{option.label}</span>
                          <div className="relative">
                            <InformationCircleIcon className="h-4 w-4 text-gray-400" />
                            <div className="absolute left-full top-1/2 z-10 ml-2 hidden w-64 -translate-y-1/2 rounded bg-gray-800 px-2 py-1 text-xs text-white shadow-lg group-hover:block">
                              <p className="font-medium">{option.description}</p>
                              <p className="mt-1 text-gray-300">
                                {t("versionBump.example")}: {option.example}
                              </p>
                            </div>
                          </div>
                        </div>
                        <p className="text-sm text-gray-500">{option.description}</p>
                      </div>
                    </label>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <label htmlFor="commitMessage" className="mb-2 block text-sm font-medium text-gray-900">
                {t("versionBump.commitMessage")}
              </label>
              <textarea
                id="commitMessage"
                value={commitMessage}
                onChange={(e) => setCommitMessage(e.target.value)}
                placeholder={t("versionBump.commitPlaceholder")}
                required
                rows={3}
                className="w-full rounded-md border border-gray-300 px-3 py-2 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="mt-1 text-sm text-gray-500">
                {t("versionBump.counter", { count: commitMessage.length })}
              </p>
            </div>
          </div>

          <div className="mt-6 flex justify-end space-x-3 border-t border-gray-200 pt-4">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="rounded-md border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50"
            >
              {t("common.cancel")}
            </button>
            <button
              type="submit"
              disabled={!commitMessage.trim() || isSubmitting}
              className="rounded-md border border-transparent bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isSubmitting ? (
                <div className="flex items-center space-x-2">
                  <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path
                      className="opacity-75"
                      fill="currentColor"
                      d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                    ></path>
                  </svg>
                  <span>{t("versionBump.creating")}</span>
                </div>
              ) : (
                t("versionBump.create")
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default VersionBumpDialog;
