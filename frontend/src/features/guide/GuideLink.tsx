import { BookOpenIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { HELP_START } from "../help/helpArticles";
import { useHelpOpener } from "../help/opening/helpOpening";


interface GuideLinkProps {
  className?: string;
}

/** The help center's start (web-app.md WA-6), opened as Personal preferences say. */
export default function GuideLink({ className }: GuideLinkProps) {
  const { t } = useTranslation();
  const { linkProps } = useHelpOpener();
  return (
    <a {...linkProps(HELP_START)} className={className} title={t("app.guideTitle")}>
      <BookOpenIcon className="mr-1 inline h-4 w-4 align-[-2px]" aria-hidden="true" />
      {t("app.guide")}
    </a>
  );
}
