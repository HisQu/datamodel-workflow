import { BookOpenIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";

/**
 * The three-lesson guide: static pages in `public/guide/`, served beside the app. It opens
 * in its own window so it can be read next to the page it describes. The file name is
 * explicit: Vite's development server answers a bare `/guide/` with the app itself.
 */
export const GUIDE_PATH = "/guide/index.html";

interface GuideLinkProps {
  className?: string;
}

export default function GuideLink({ className }: GuideLinkProps) {
  const { t } = useTranslation();
  return (
    <a href={GUIDE_PATH} target="_blank" rel="noopener" className={className} title={t("app.guideTitle")}>
      <BookOpenIcon className="mr-1 inline h-4 w-4 align-[-2px]" aria-hidden="true" />
      {t("app.guide")}
    </a>
  );
}
