import { QuestionMarkCircleIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { useMatches } from "react-router";
import TopbarControl from "../../ui/buttons/TopbarControl";
import MenuButton, { type MenuItem } from "../../ui/overlays/MenuButton";
import { GLOSSARY, GUIDE_START, helpArticleHref, helpArticleOfMatches } from "./helpArticles";

/** The "?" at the right end of the top bar (web-app.md WA-6): help on this page, the guide
 * and the glossary, each in its own window. */
export default function HelpMenu({ className }: { className?: string }) {
  const { t } = useTranslation();
  const article = helpArticleOfMatches(useMatches());
  const items: MenuItem[] = [
    ...(article === null ? [] : [{ id: "page", label: t("help.thisPage"), action: { kind: "open", href: helpArticleHref(article, t) } } as const]),
    { id: "guide", label: t("help.guide"), action: { kind: "open", href: GUIDE_START } },
    { id: "glossary", label: t("help.glossary"), action: { kind: "open", href: GLOSSARY } },
  ];
  return (
    <MenuButton
      className={className}
      align="right"
      width="md"
      sections={[{ id: "help", items }]}
      renderTrigger={(trigger) => (
        <TopbarControl {...trigger} className="px-2" aria-label={t("help.open")} title={t("help.open")}>
          <QuestionMarkCircleIcon className="h-5 w-5" aria-hidden="true" />
        </TopbarControl>
      )}
    />
  );
}
