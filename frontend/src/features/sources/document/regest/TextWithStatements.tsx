import { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import type { AcceptedResult } from "../../../../api/knowledgeData/lensDecoders";
import { formatDocumentVersionRef } from "../../../../shared/references/contentReferences";
import type { EvidenceMark } from "../../../annotation/textEvidence";
import type { ChatReference } from "../../../chatReferences";
import { absorbNamedIndividuals, groupIndividuals } from "../../../knowledgeData/abox/aboxViewModel";
import DocumentParts, { type DrawnAnnotations } from "../parts/DocumentParts";
import PartStatements from "./PartStatements";
import { itemKeys, regestParts } from "./regestParts";

interface TextWithStatementsProps {
  readonly document: Pick<SourceDocument, "ref" | "fullText" | "segments" | "metadata">;
  /** What was accepted about the document; evidence on other versions is not drawn. */
  readonly results: readonly AcceptedResult[];
  /** The annotation set drawn on the text; `null` draws none. */
  readonly annotations: DrawnAnnotations | null;
  /** Where selecting text asks the agent about it (F96); `undefined` without a project. */
  readonly askInProject: string | undefined;
  /** What a selection in the text also sends, such as the annotation set on screen (PC-6). */
  readonly askWith: Omit<ChatReference, "quote"> | null;
}

/**
 * A document's text with the statements about it (O-1), for any page that shows them so: the
 * Documents page now, a result's page and its acceptance step next. The text shows once, part by
 * part; each statement sits beside the part that holds most of its words, once
 * (`absorbNamedIndividuals`). Pointing at a statement or its words highlights both; clicking
 * keeps them highlighted and brings the other side into view; Escape lets go.
 */
export default function TextWithStatements({ document, results, annotations, askInProject, askWith }: TextWithStatementsProps) {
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
    selected: new Set(selected ?? []),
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
  return (
    <div ref={container} onKeyDown={(event) => { if (event.key === "Escape") setSelected(null); }}>
      <DocumentParts
        document={document}
        annotations={annotations}
        evidence={marks.length === 0 ? null : { marks, ...focus }}
        asides={new Map([...byPart].map(([segmentPath, items]) => [segmentPath, <PartStatements key={segmentPath} items={items} individuals={individuals} focus={focus} askInProject={askInProject} />]))}
        askInProject={askInProject}
        askWith={askWith}
      />
    </div>
  );
}
