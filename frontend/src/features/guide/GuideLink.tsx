import { BookOpenIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { GUIDE_START } from "../help/helpArticles";
import ButtonLink from "../../ui/buttons/ButtonLink";

interface GuideLinkProps {
  /** Shown as a button, as a call to action on its own (F48); else a link styled by `className`. */
  asButton?: boolean;
  className?: string;
}

/** The three-lesson guide (`public/guide/`), in its own window so it can be read next to
 * the page it describes. */
export default function GuideLink({ asButton = false, className }: GuideLinkProps) {
  const { t } = useTranslation();
  const content = (
    <>
      <BookOpenIcon className={asButton ? "h-4 w-4" : "mr-1 inline h-4 w-4 align-[-2px]"} aria-hidden="true" />
      {t("app.guide")}
    </>
  );
  return asButton ? (
    <ButtonLink href={GUIDE_START} target="_blank" rel="noopener" size="xs" className={className} title={t("app.guideTitle")}>
      {content}
    </ButtonLink>
  ) : (
    <a href={GUIDE_START} target="_blank" rel="noopener" className={className} title={t("app.guideTitle")}>
      {content}
    </a>
  );
}
