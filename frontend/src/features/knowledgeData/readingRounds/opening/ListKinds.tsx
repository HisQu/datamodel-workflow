import { useTranslation } from "react-i18next";
import type { LabelListNames } from "../../../annotation";
import { ItemReferenceName } from "../../../items";
import { termName, type TermCards } from "../../../ontology";
import { classesByKind } from "./roundOpening";

/**
 * Under a chosen list, read only: one line for each kind of thing its classes attach to, by the data model's name, with
 * how many apply there, and the list itself to open (the owner, 15 Dec: "what types of error type model we use etc.? Like
 * for per type of thing").
 */
/**
 * `cards`: the data model's terms at its latest version, `null` if they could not be read (a term's own name stands in);
 * `statementClass`: the project's, whose classes apply to the marked words every statement has (the round's rule, `applying_error_types`).
 */
export default function ListKinds({
  list,
  names,
  cards,
  statementClass,
}: {
  list: string;
  names: LabelListNames | null;
  cards: TermCards | null;
  statementClass: string;
}) {
  const { t, i18n } = useTranslation();
  if (names === null) return null;
  const kind = (term: string) =>
    term === statementClass
      ? t("data.readingRounds.opening.markedWords")
      : termName(term, cards, i18n.resolvedLanguage ?? "en");
  return (
    <ul className="app-text-muted space-y-0.5 text-xs">
      {[...classesByKind(names.terms)].map(([term, count]) => (
        <li key={term}>
          {term === ""
            ? t("data.readingRounds.opening.anyKind", { count })
            : t("data.readingRounds.opening.ofKind", { count, kind: kind(term) })}
        </li>
      ))}
      <li>
        <ItemReferenceName reference={list} showVersion={false} />
      </li>
    </ul>
  );
}
