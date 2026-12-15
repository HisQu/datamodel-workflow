import { useTranslation } from "react-i18next";
import { parseCollectionVersionRef } from "../../../../shared/references/contentReferences";
import type { LabelListNames } from "../../../annotation";
import { ItemReferenceName } from "../../../items";
import { termName, useTermCardsByCommit } from "../../../ontology";
import { classesByKind } from "./roundOpening";

/**
 * Under a chosen list, read only: one line for each kind of thing its classes attach to, by the data model's name, with
 * how many apply there, and the list itself to open (the owner, 15 Dec: "what types of error type model we use etc.? Like
 * for per type of thing").
 */
export default function ListKinds({ projectId, list, names }: { projectId: string; list: string; names: LabelListNames | null }) {
  const { t, i18n } = useTranslation();
  const commit = parseCollectionVersionRef(list)?.commit ?? "";
  const cards = useTermCardsByCommit(projectId, [commit]).get(commit) ?? null;
  if (names === null) return null;
  return (
    <ul className="app-text-muted space-y-0.5 text-xs">
      {[...classesByKind(names.terms)].map(([term, count]) => (
        <li key={term}>{term === "" ? t("data.readingRounds.opening.anyKind", { count }) : t("data.readingRounds.opening.ofKind", { count, kind: termName(term, cards, i18n.resolvedLanguage ?? "en") })}</li>
      ))}
      <li><ItemReferenceName reference={list} showVersion={false} /></li>
    </ul>
  );
}
