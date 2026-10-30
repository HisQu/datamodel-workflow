import { useMemo, useRef, useState, type KeyboardEvent, type ReactNode, type RefObject } from "react";
import { useTranslation } from "react-i18next";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import type { AcceptedResult } from "../../../../api/knowledgeData/lensDecoders";
import { formatDocumentVersionRef } from "../../../../shared/references/contentReferences";
import type { EvidenceLayer, EvidenceMark } from "../../../annotation/textEvidence";
import { absorbNamedIndividuals, groupIndividuals } from "../../../knowledgeData/abox/aboxViewModel";
import PartStatements, { itemKeys } from "./PartStatements";
import { regestParts } from "./regestParts";

export interface StatementsOnText {
  /** For `DocumentParts`: each part's statements, by segment path. */
  readonly asides: ReadonlyMap<string, ReactNode>;
  /** For `DocumentParts`: the statements' words on the text; `null` without statements. */
  readonly evidence: EvidenceLayer | null;
  /** For the element around both: where a chosen statement's other side is brought into view, and Escape lets it go. */
  readonly containerProps: { readonly ref: RefObject<HTMLDivElement | null>; readonly onKeyDown: (event: KeyboardEvent) => void };
}

/**
 * Statements on the text of the document they were written about (O-1), for any page that shows
 * them so: the Documents page now, a result's page and its acceptance step next. Each sits beside
 * the part that holds most of its words, once (`absorbNamedIndividuals`); pointing at a statement
 * or its words highlights both, and clicking keeps them highlighted and brings the other side into
 * view. Only evidence on this exact version is drawn.
 */
export function useStatementsOnText(
  document: Pick<SourceDocument, "ref" | "segments">,
  results: readonly AcceptedResult[],
  /** Where selecting a statement's words asks the agent about its result (F96); `undefined` without a project. */
  askInProject: string | undefined,
): StatementsOnText {
  const { i18n } = useTranslation();
  const [pointed, setPointed] = useState<readonly string[] | null>(null);
  const [selected, setSelected] = useState<readonly string[] | null>(null);
  const container = useRef<HTMLDivElement>(null);
  const shown = formatDocumentVersionRef(document.ref);
  const language = i18n.resolvedLanguage ?? "en";
  const individuals = useMemo(() => groupIndividuals(results.flatMap((result) => result.statements), language), [results, language]);
  const byPart = useMemo(() => {
    const placed = regestParts(document.segments, results);
    return new Map([...placed].map(([segmentPath, statements]) => [segmentPath, absorbNamedIndividuals(statements, individuals, () => false)]));
  }, [document.segments, results, individuals]);
  // Every statement key leads to all the keys of the line that shows it.
  const lineKeys = useMemo(() => new Map([...byPart.values()].flat().flatMap((item) => itemKeys(item).map((key) => [key, itemKeys(item)] as const))), [byPart]);
  const marks = useMemo((): EvidenceMark[] => results.flatMap((result) => result.statements.flatMap((statement) => statement.evidence
    .filter((span) => span.segment.split("#")[0] === shown)
    .map((span) => ({ key: `${result.source}#${String(statement.number)}`, start: span.start, end: span.end })))), [results, shown]);

  const linesOf = (keys: readonly string[]) => [...new Set(keys.flatMap((key) => lineKeys.get(key) ?? [key]))];
  const focus = {
    highlighted: new Set(pointed ?? selected ?? []),
    onPoint: (keys: readonly string[] | null) => { setPointed(keys === null ? null : linesOf(keys)); },
    onSelect: (keys: readonly string[]) => {
      const lines = linesOf(keys);
      const again = selected !== null && lines.every((key) => selected.includes(key));
      setSelected(again ? null : lines);
      if (again) return;
      // The other side comes into view: the line for clicked words, the words for a clicked line.
      requestAnimationFrame(() => {
        container.current?.querySelector(`[data-statements~=${JSON.stringify(lines[0] ?? "")}]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
        container.current?.querySelector(".app-evidence-highlighted")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
      });
    },
  };
  return {
    asides: new Map([...byPart].map(([segmentPath, items]) => [segmentPath, <PartStatements key={segmentPath} items={items} individuals={individuals} focus={focus} askInProject={askInProject} />])),
    evidence: marks.length === 0 ? null : { marks, ...focus },
    containerProps: { ref: container, onKeyDown: (event) => { if (event.key === "Escape") setSelected(null); } },
  };
}
