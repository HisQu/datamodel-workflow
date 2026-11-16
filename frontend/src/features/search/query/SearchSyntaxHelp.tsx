import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import HoverHint from "../../../ui/feedback/HoverHint";

/** Whether the search behind a field takes fuzzy words; `unknown` until the engine is known. */
export type FuzzySupport = "available" | "unavailable" | "unknown";

/**
 * What a search says of documents' keys: nothing (a search of library items); that a key finds
 * its document first (TR-B4-03); or also that a key may end in a version or a segment, where the
 * search opens what it finds (F135).
 */
export type KeyHelp = "none" | "findsDocument" | "opensAddress";

/**
 * How DMW's search works, beside the search field on hover or focus of its mark (#191, #209 2.2;
 * IM-RULES hints). A search of documents explains, after v1's "How search works" by Simeon
 * (Johannes, 16 Nov), the query, its commands, where it searches, the order and the results; each
 * filter explains itself at its field. A search of library items takes the query alone.
 * Every sentence states what the search does (`server/src/dmw/content/search/`, its behaviour
 * cases in `server/tests/content/search/search_behaviour_cases.toml`).
 */
export default function SearchSyntaxHelp({ fuzzy, keyHelp }: { fuzzy: FuzzySupport; keyHelp: KeyHelp }) {
  const { t } = useTranslation();
  const documents = keyHelp !== "none";
  return (
    <HoverHint name={t("search.help.title")}>
      <span className="block text-xs font-semibold">{t("search.help.title")}</span>
      <HelpSection title={t("search.help.query")}>
        {documents ? <li>{t("search.help.key")}</li> : null}
        {keyHelp === "opensAddress" ? <li>{t("search.help.address")}</li> : null}
        <li>{t("search.help.words")}</li>
        <li>{t("search.help.partial")}</li>
        <li>{t("search.help.or")}</li>
        <li>{t("search.help.phrase")}</li>
        <li>
          {t("search.help.fuzzy")}
          {fuzzy === "unavailable" ? <strong className="block">{t("search.help.fuzzyLightMode")}</strong> : null}
        </li>
      </HelpSection>
      {documents ? (
        <>
          <HelpSection title={t("search.help.commands")}>
            <li>{t("search.help.commandType")}</li>
            <li>{t("search.help.commandScoring")}</li>
            <li>{t("search.help.commandStatements")}</li>
            <li>{t("search.help.commandLabels")}</li>
            <li>{t("search.help.commandClear")}</li>
          </HelpSection>
          <HelpSection title={t("search.help.where")}>
            <li>{t("search.help.whereDefault")}</li>
          </HelpSection>
          <HelpSection title={t("search.help.order")}>
            <li>{t("search.help.orderKeys")}</li>
            <li>{t("search.help.orderRanked")}</li>
          </HelpSection>
          <HelpSection title={t("search.help.results")}>
            <li>{t("search.help.resultsShown")}</li>
            <li>{t("search.help.resultsMore")}</li>
          </HelpSection>
        </>
      ) : null}
    </HoverHint>
  );
}

function HelpSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <span className="mt-2 block text-xs font-semibold">{title}</span>
      <ul className="mt-0.5 list-disc space-y-0.5 pl-5 text-xs">{children}</ul>
    </>
  );
}
