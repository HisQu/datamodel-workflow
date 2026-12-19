import { useContext } from "react";
import { useTranslation } from "react-i18next";
import { useRegestActions, type TermLinkProps } from "./actions";
import { kindName, termName } from "./host";
import { DetailLevelContext } from "./statements/detailLevel";

/** A term by its name in the reader's language, a link where the page gives one; its IRI shows on hover at Technical. */
export default function TermLink(props: TermLinkProps) {
  const { termLink } = useRegestActions();
  const { i18n } = useTranslation();
  const technical = useContext(DetailLevelContext) === "technical";
  if (termLink !== undefined) return termLink(props);
  return <span title={technical ? props.iri : undefined}>{props.children ?? termName(props.iri, props.cards, i18n.resolvedLanguage ?? "en")}</span>;
}

/** A kind, the class a card or chip names something by: in sentence case whatever case its label has, as the text's marks
 * name it, so kinds read one way everywhere ("Benefice", "Place"; the reading round's picture review, 18 Dec). */
export function KindLink({ iri, commit, cards }: Omit<TermLinkProps, "children">) {
  const { i18n } = useTranslation();
  return <TermLink iri={iri} commit={commit} cards={cards}>{kindName(iri, cards, i18n.resolvedLanguage ?? "en")}</TermLink>;
}
