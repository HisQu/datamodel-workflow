import React, { useState } from "react";
import { InformationCircleIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { calculateNextVersion, formatVersionWithPrefix } from "../utils/versionUtils";
import AppButton from "./ui/AppButton";
import HoverTooltip from "./ui/HoverTooltip";
import LoadingIndicator from "./ui/LoadingIndicator";
import ModalShell from "./ui/ModalShell";
import { classNames } from "./ui/classNames";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "./ui/formStyles";

interface VersionBumpDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (
    versionType: "major" | "minor" | "patch",
    commitMessage: string
  ) => Promise<boolean>;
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
  const [submitError, setSubmitError] = useState<string | null>(null);

  const nextVersion = formatVersionWithPrefix(
    calculateNextVersion(currentVersion, selectedVersionType)
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!commitMessage.trim()) return;

    setIsSubmitting(true);
    setSubmitError(null);
    try {
      const success = await onSubmit(selectedVersionType, commitMessage.trim());
      if (success) {
        setCommitMessage("");
        setSelectedVersionType("patch");
      } else {
        setSubmitError(t("versionBump.submitFailed"));
      }
    } catch (error) {
      setSubmitError(error instanceof Error ? error.message : t("versionBump.submitFailed"));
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
    <ModalShell
      title={t("versionBump.title")}
      onClose={onClose}
      size="md"
      bodyClassName="max-h-[calc(92vh-72px)] overflow-y-auto px-6 py-4"
    >
      <form onSubmit={handleSubmit}>
        <div className="space-y-4">
            <div>
              <p className="app-text-muted text-sm">
                {t("versionBump.currentVersion")} <span className="app-text font-medium">{currentVersion}</span>
              </p>
              <p className="app-text-muted text-sm">
                {t("versionBump.nextVersion")} <span className="app-text-accent font-medium">{nextVersion}</span>
              </p>
            </div>

            <div>
              <label className={FORM_LABEL_WITH_SPACING_CLASS}>
                {t("versionBump.changeType")}
              </label>
              <div className="space-y-2">
                {options.map((option) => (
                  <div key={option.value}>
                    <label
                      className={classNames(
                        "app-choice-card",
                        selectedVersionType === option.value && "app-choice-card-selected"
                      )}
                    >
                      <input
                        type="radio"
                        name="versionType"
                        value={option.value}
                        checked={selectedVersionType === option.value}
                        onChange={(e) =>
                          setSelectedVersionType(e.target.value as "major" | "minor" | "patch")
                        }
                        className="app-choice-input"
                      />
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <span className="app-choice-title">{option.label}</span>
                          <HoverTooltip
                            width="md"
                            tooltip={
                              <>
                                <p className="app-text font-medium">{option.description}</p>
                                <p className="app-text-muted mt-1">
                                  {t("versionBump.example")}: {option.example}
                                </p>
                              </>
                            }
                          >
                            <InformationCircleIcon className="app-icon-subtle h-4 w-4" />
                          </HoverTooltip>
                        </div>
                        <p className="app-choice-description">{option.description}</p>
                      </div>
                    </label>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <label htmlFor="commitMessage" className={FORM_LABEL_CLASS}>
                {t("versionBump.commitMessage")}
              </label>
              <textarea
                id="commitMessage"
                value={commitMessage}
                onChange={(e) => setCommitMessage(e.target.value)}
                placeholder={t("versionBump.commitPlaceholder")}
                required
                rows={3}
                className={`${FORM_CONTROL_CLASS} font-mono`}
              />
              <p className="app-help-text">
                {t("versionBump.counter", { count: commitMessage.length })}
              </p>
              {submitError ? <p className="app-error-text mt-2">{submitError}</p> : null}
            </div>
          </div>

          <div className="app-modal-actions-row">
            <AppButton
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              variant="secondary"
            >
              {t("common.cancel")}
            </AppButton>
            <AppButton
              type="submit"
              disabled={!commitMessage.trim() || isSubmitting}
              variant="primary"
            >
              {isSubmitting ? (
                <LoadingIndicator label={t("versionBump.creating")} className="py-0 [&>span]:text-sm" />
              ) : (
                t("versionBump.create")
              )}
            </AppButton>
          </div>
      </form>
    </ModalShell>
  );
};

export default VersionBumpDialog;
