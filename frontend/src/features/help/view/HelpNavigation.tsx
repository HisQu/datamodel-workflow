import { useTranslation } from "react-i18next";
import { classNames } from "../../../ui/styles/classNames";
import { helpContent } from "../content/helpContent";
import { helpLanguageOf } from "../content/helpLanguage";
import { HELP_GROUPS, type HelpPageId } from "../content/helpPages";
import HelpPageLink from "./HelpPageLink";

/** The topics on the left, every page under its group; below 1024 px it folds into "Topics". */
export default function HelpNavigation({ current }: { current: HelpPageId | null }) {
  const { t, i18n } = useTranslation();
  const pages = helpContent(helpLanguageOf(i18n.resolvedLanguage));
  const groups = (
    <ul className="space-y-5">
      {HELP_GROUPS.map((group) => (
        <li key={group.id}>
          <p className="app-text-muted mb-1 px-3 text-xs font-semibold uppercase tracking-wide">
            {t(`help.groups.${group.id}`)}
          </p>
          <ul className="space-y-0.5">
            {group.pages.map((page) => (
              <li key={page}>
                <HelpPageLink
                  place={{ page, section: null }}
                  aria-current={page === current ? "page" : undefined}
                  className={classNames(
                    "app-nav-item block px-3 py-1.5 text-sm",
                    page === current && "app-nav-item-active",
                  )}
                >
                  {pages.get(page)?.title}
                </HelpPageLink>
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
  return (
    <nav aria-label={t("help.topics")} className="contents">
      <div className="sticky top-16 hidden max-h-[calc(100vh-4rem)] w-64 shrink-0 overflow-y-auto py-8 lg:block">
        {groups}
      </div>
      <details className="app-card-muted fixed bottom-4 left-4 z-40 max-h-[70vh] overflow-y-auto rounded-lg p-2 shadow lg:hidden">
        <summary className="app-text cursor-pointer px-2 py-1 text-sm font-semibold">{t("help.topics")}</summary>
        <div className="pt-2">{groups}</div>
      </details>
    </nav>
  );
}
