import { ArrowPathIcon } from "@heroicons/react/20/solid";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";

/**
 * "Check this version" as it looks wherever checks can run again: a change set's head on the review page
 * (`CheckVersionButton`), a version on the Data model page. `quiet` is a card's or panel's look.
 */
export default function CheckAgainButton({
  onClick,
  quiet = false,
  disabled = false,
  title,
  className,
}: {
  onClick: () => void;
  quiet?: boolean;
  disabled?: boolean;
  title?: string;
  className?: string;
}) {
  const { t } = useTranslation();
  return (
    <AppButton
      size={quiet ? "xs" : "sm"}
      variant={quiet ? "ghost" : "primary"}
      disabled={disabled}
      title={title}
      className={className}
      onClick={onClick}
    >
      <ArrowPathIcon className="h-3.5 w-3.5" aria-hidden="true" />
      {t("reviews.checks.checkVersion")}
    </AppButton>
  );
}
