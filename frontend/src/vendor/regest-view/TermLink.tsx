import { useContext } from "react";
import { useTranslation } from "react-i18next";
import { useRegestActions, type TermLinkProps } from "./actions";
import { termName } from "./host";
import { DetailLevelContext } from "./statements/detailLevel";

/** A term by its name in the reader's language, a link where the page gives one; its IRI shows on hover at Technical. */
export default function TermLink(props: TermLinkProps) {
  const { termLink } = useRegestActions();
  const { i18n } = useTranslation();
  const technical = useContext(DetailLevelContext) === "technical";
  if (termLink !== undefined) return termLink(props);
  return <span title={technical ? props.iri : undefined}>{props.children ?? termName(props.iri, props.cards, i18n.resolvedLanguage ?? "en")}</span>;
}
