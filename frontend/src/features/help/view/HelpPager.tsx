import { useTranslation } from "react-i18next";
import { helpContent } from "../content/helpContent";
import { helpLanguageOf } from "../content/helpLanguage";
import { helpNeighbours, type HelpPageId } from "../content/helpPages";
import HelpPageLink from "./HelpPageLink";

/** Previous and next page in reading order, at the end of a page. */
export default function HelpPager({ current }: { current: HelpPageId }) {
  const { t, i18n } = useTranslation();
  const pages = helpContent(helpLanguageOf(i18n.resolvedLanguage));
  const { previous, next } = helpNeighbours(current);
  const card = "app-card-muted block flex-1 rounded-lg border px-4 py-3 hover:border-[var(--app-accent)]";
  return (
    <nav aria-label={t("help.pager")} className="mt-12 flex gap-4 border-t pt-6">
      {previous === null ? (
        <span className="flex-1" />
      ) : (
        <HelpPageLink place={{ page: previous, section: null }} className={card}>
          <span className="app-text-muted block text-xs">{t("help.previous")}</span>
          <span className="app-link font-semibold">{pages.get(previous)?.title}</span>
        </HelpPageLink>
      )}
      {next === null ? (
        <span className="flex-1" />
      ) : (
        <HelpPageLink place={{ page: next, section: null }} className={`${card} text-right`}>
          <span className="app-text-muted block text-xs">{t("help.next")}</span>
          <span className="app-link font-semibold">{pages.get(next)?.title}</span>
        </HelpPageLink>
      )}
    </nav>
  );
}
