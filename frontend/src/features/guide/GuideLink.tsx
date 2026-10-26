import { BookOpenIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { GUIDE_START } from "../help/helpArticles";


interface GuideLinkProps {
  className?: string;
}

/** The three-lesson guide (`public/guide/`), in its own window so it can be read next to
 * the page it describes. */
export default function GuideLink({ className }: GuideLinkProps) {
  const { t } = useTranslation();
  return (
    <a href={GUIDE_START} target="_blank" rel="noopener" className={className} title={t("app.guideTitle")}>
      <BookOpenIcon className="mr-1 inline h-4 w-4 align-[-2px]" aria-hidden="true" />
      {t("app.guide")}
    </a>
  );
}
