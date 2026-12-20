import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { classNames } from "../../../ui/styles/classNames";
import type { HelpPage } from "../content/helpContent";
import HelpPageLink from "./HelpPageLink";

/** "On this page": the page's sections, the one being read marked; from 1280 px. */
export default function HelpOutline({ page }: { page: HelpPage }) {
  const { t } = useTranslation();
  const active = useSectionInView(page);
  if (page.sections.length === 0) return null;
  return (
    <nav
      aria-label={t("help.onThisPage")}
      className="sticky top-16 hidden max-h-[calc(100vh-4rem)] w-56 shrink-0 overflow-y-auto py-8 xl:block"
    >
      <p className="app-text-muted mb-2 text-xs font-semibold uppercase tracking-wide">{t("help.onThisPage")}</p>
      <ul className="space-y-1 border-l text-sm">
        {page.sections.map((section) => (
          <li key={section.id}>
            <HelpPageLink
              place={{ page: page.id, section: section.id }}
              aria-current={section.id === active ? "location" : undefined}
              className={classNames(
                "-ml-px block border-l-2 py-0.5 hover:text-[var(--app-accent)]",
                section.depth === 3 ? "pl-6" : "pl-3",
                section.id === active
                  ? "border-[var(--app-accent)] text-[var(--app-accent)]"
                  : "app-text-muted border-transparent",
              )}
            >
              {section.heading}
            </HelpPageLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/** The section whose heading was passed last while scrolling down; the first at the top. */
function useSectionInView(page: HelpPage): string | null {
  const [active, setActive] = useState<string | null>(null);
  useEffect(() => {
    const headings = page.sections
      .map((section) => document.getElementById(section.id))
      .filter((heading) => heading !== null);
    if (headings.length === 0) return undefined;
    const update = () => {
      // A heading counts as passed once it is above a quarter of the window, below the top bar.
      const line = window.innerHeight / 4;
      const passed = headings.filter((heading) => heading.getBoundingClientRect().top <= line);
      setActive((passed.at(-1) ?? headings[0])?.id ?? null);
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => {
      window.removeEventListener("scroll", update);
    };
  }, [page]);
  return active;
}
