import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useParams } from "react-router";
import { ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import { helpContent } from "../content/helpContent";
import { helpLanguageOf } from "../content/helpLanguage";
import { HELP_START_PAGE, helpGroupOf, isHelpPageId } from "../content/helpPages";
import HelpArticle from "./HelpArticle";
import HelpNavigation from "./HelpNavigation";
import HelpOutline from "./HelpOutline";
import HelpPager from "./HelpPager";
import HelpTopBar from "./HelpTopBar";

/**
 * The help center (web-app.md WA-6), at `/help/<page>#<section>`: the app's top bar with
 * search, "?" to leave and the account menu; under it the topics on the left, the page in a
 * readable column with breadcrumbs and previous and next, and "On this page" on the right.
 * It is part of the app, so it shares its theme, language and session, and it opens
 * without signing in.
 */
export default function HelpCenterPage() {
  const { t, i18n } = useTranslation();
  const { page: pageParameter } = useParams();
  const location = useLocation();
  const { hash } = location;
  const state: unknown = location.state;
  const pageId = pageParameter === undefined ? HELP_START_PAGE : pageParameter;
  const page = isHelpPageId(pageId) ? (helpContent(helpLanguageOf(i18n.resolvedLanguage)).get(pageId) ?? null) : null;

  useEffect(() => {
    document.title = `${page?.title ?? t("help.notFound.title")} · ${t("help.title")}`;
  }, [page, t]);

  // The section in the address, once its page shows; the top for a page without one.
  useEffect(() => {
    const section = hash === "" ? null : document.getElementById(decodeURIComponent(hash.slice(1)));
    if (section === null) window.scrollTo({ top: 0 });
    else section.scrollIntoView({ block: "start" });
  }, [page, hash]);

  return (
    <div className="app-shell min-h-screen">
      <HelpTopBar />
      <div className="mx-auto flex w-full max-w-screen-2xl gap-8 px-4 lg:px-6">
        <HelpNavigation current={page?.id ?? null} />
        <main id="help-content" className="min-w-0 flex-1 py-8" tabIndex={-1}>
          {page === null ? (
            <div className="app-markdown prose max-w-3xl">
              <h1>{t("help.notFound.title")}</h1>
              <p>
                {t("help.notFound.text")}{" "}
                <Link to={ROUTE_PATTERNS.help} state={state}>
                  {t("help.notFound.start")}
                </Link>
              </p>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl">
              <nav aria-label={t("help.breadcrumbs")} className="app-text-muted mb-4 text-sm">
                <ol className="flex flex-wrap gap-1">
                  <li>
                    <Link to={ROUTE_PATTERNS.help} state={state} className="app-link">
                      {t("help.title")}
                    </Link>
                    <span aria-hidden="true"> ›</span>
                  </li>
                  <li>
                    {t(`help.groups.${helpGroupOf(page.id)}`)}
                    <span aria-hidden="true"> ›</span>
                  </li>
                  <li aria-current="page" className="app-text">
                    {page.title}
                  </li>
                </ol>
              </nav>
              <HelpArticle markdown={page.markdown} />
              <HelpPager current={page.id} />
            </div>
          )}
        </main>
        {page === null ? null : <HelpOutline page={page} />}
      </div>
    </div>
  );
}
