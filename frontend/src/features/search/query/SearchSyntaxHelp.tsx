import { useTranslation } from "react-i18next";

/** Whether the search behind a field takes fuzzy words; `unknown` until the engine is known. */
export type FuzzySupport = "available" | "unavailable" | "unknown";

/** The four rules of DMW's search syntax, folded away until asked for. */
export default function SearchSyntaxHelp({ fuzzy }: { fuzzy: FuzzySupport }) {
  const { t } = useTranslation();
  return (
    <details className="app-help-text text-xs">
      <summary className="cursor-pointer">{t("search.syntax.title")}</summary>
      <ul className="mt-1 list-disc space-y-0.5 pl-5">
        <li>{t("search.syntax.words")}</li>
        <li>{t("search.syntax.phrase")}</li>
        <li>{t("search.syntax.or")}</li>
        <li>
          {t("search.syntax.fuzzy")}
          {fuzzy === "unavailable" ? <strong className="block">{t("search.syntax.fuzzyLightMode")}</strong> : null}
        </li>
      </ul>
    </details>
  );
}
