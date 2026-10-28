import { QuestionMarkCircleIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import TopbarControl from "../../ui/buttons/TopbarControl";
import MenuButton, { type MenuSection } from "../../ui/overlays/MenuButton";
import { useIssueReport } from "../issueReports/issueReportContext";
import { HELP_ARTICLES, HELP_GLOSSARY, HELP_START, type HelpArticleId } from "./helpArticles";
import { useHelpOpener } from "./opening/helpOpening";

/** The "?" in the top bar, left of the account menu (web-app.md WA-6): help on this page, the
 * guide and the glossary, opened as Personal preferences say, then "Report a problem…" (F13).
 * `article` is the help of the page worked in, which the shell reads from its route. */
export default function HelpMenu({ className, article }: { className?: string; article: HelpArticleId | null }) {
  const { t } = useTranslation();
  const openIssueReport = useIssueReport();
  const { open } = useHelpOpener();
  const sections: MenuSection[] = [
    {
      id: "help",
      items: [
        ...(article === null ? [] : [{ id: "page", label: t("help.thisPage"), action: { kind: "select", onSelect: () => { open(HELP_ARTICLES[article]); } } } as const]),
        { id: "guide", label: t("help.guide"), action: { kind: "select", onSelect: () => { open(HELP_START); } } },
        { id: "glossary", label: t("help.glossary"), action: { kind: "select", onSelect: () => { open(HELP_GLOSSARY); } } },
      ],
    },
    {
      id: "report",
      items: openIssueReport === null ? [] : [{ id: "report", label: t("issueReports.menuItem"), action: { kind: "select", onSelect: () => { openIssueReport(); } } }],
    },
  ];
  return (
    <MenuButton
      className={className}
      align="right"
      width="md"
      sections={sections}
      renderTrigger={(trigger) => (
        <TopbarControl {...trigger} className="px-2" aria-label={t("help.open")} title={t("help.open")}>
          <QuestionMarkCircleIcon className="h-5 w-5" aria-hidden="true" />
        </TopbarControl>
      )}
    />
  );
}
