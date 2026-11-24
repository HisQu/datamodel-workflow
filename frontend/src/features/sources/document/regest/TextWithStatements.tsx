import { useCallback, useMemo, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import { useReportShown } from "../../../../shared/loading/shownToConfirm";
import { formatDocumentVersionRef } from "../../../../shared/references/contentReferences";
import type { EvidenceMark } from "../../../annotation/textEvidence";
import type { ChatReference } from "../../../chatReferences";
import { absorbNamedIndividuals, describeStatement, groupIndividuals, layOutStatement, mostSpecificClasses, nestSaid, saidFirst, type ShownStatement } from "../../../knowledgeData/abox/aboxViewModel";
import { profileOf, sharedProfile, useAboxViews, viewGroup } from "../../../knowledgeData/abox/aboxViewProfile";
import { statementCard } from "../../../knowledgeData/abox/statementCard";
import { DetailLevelContext } from "../../../knowledgeData";
import { termName, useTermCardsByCommit } from "../../../ontology";
import DocumentParts, { type DrawnAnnotations } from "../parts/DocumentParts";
import { conclusionsOf } from "./conclusions/regestConclusions";
import PartStatements from "./PartStatements";
import { partFacts, regestSummary, sourceTextCount, type TextFacts } from "./regestFacts";
import RegestHeader, { TextHead } from "./RegestHeader";
import RegestSections from "./RegestSections";
import { useRegestReadability } from "./useRegestReadability";
import { itemKeys, regestParts, type PlacedStatement, type RegestResult } from "./regestParts";

interface TextWithStatementsProps {
  readonly segmentLinks?: "local";
  readonly document: Pick<SourceDocument, "ref" | "fullText" | "segments" | "metadata">;
  /**
   * The project the statements belong to, whose view at each result's content version lays them
   * out and whose model versions name their terms (AB-5, document-view.md DV-4), whatever the
   * project menu chooses meanwhile (Sol review R3); `null` when it isn't known: then every row
   * shows, its terms by their own names.
   */
  readonly project: string | null;
  /** The statements drawn, accepted or not (F154); evidence on other documents or versions is not drawn. */
  readonly results: readonly RegestResult[];
  /** The annotation set drawn on the text; `null` draws none. */
  readonly annotations: DrawnAnnotations | null;
  /** Where selecting text asks the agent about it (F96); `undefined` without a project. */
  readonly askInProject: string | undefined;
  /** What a selection in the text also sends, such as the annotation set on screen (PC-6). */
  readonly askWith: Omit<ChatReference, "quote"> | null;
  /** What a statement's line also shows, such as the parts of a vita it came from. */
  readonly statementExtra?: (statement: PlacedStatement) => ReactNode;
  /** Part names for a text read from its graph, whose part keys are not addresses to show or open. */
  readonly partNames?: ReadonlyMap<string, string>;
}

/**
 * A document's text with the statements about it (O-1), for every page that shows instance data:
 * the Documents page, a result's page and its review steps (F154: one view, before and after
 * acceptance). The text shows once, part by part; each statement sits beside the part that holds
 * most of its words, once (`absorbNamedIndividuals`); one with no words in this text follows it.
 * Pointing at a statement or its words highlights both; clicking keeps them highlighted and
 * brings the other side into view; Escape lets go.
 */
export default function TextWithStatements({ document, project, results, annotations, askInProject, askWith, statementExtra, segmentLinks, partNames }: TextWithStatementsProps) {
  const { t, i18n } = useTranslation();
  const [pointed, setPointed] = useState<readonly string[] | null>(null);
  const [selected, setSelected] = useState<readonly string[] | null>(null);
  const container = useRef<HTMLDivElement>(null);
  const shown = formatDocumentVersionRef(document.ref);
  const language = i18n.resolvedLanguage ?? "en";
  const individuals = useMemo(() => groupIndividuals(results.flatMap((result) => result.statements), language), [results, language]);
  const placement = useMemo(() => regestParts(shown, document.segments, results), [shown, document.segments, results]);
  const commits = useMemo(() => [...new Set([...placement.parts.values(), placement.unplaced].flat().map((placed) => placed.modelCommit))].filter((commit) => commit !== ""), [placement]);
  const cards = useTermCardsByCommit(project, commits);
  // Each result reads with the view its own release binds, else the project's current one (DV-4).
  const aboxViews = useAboxViews(project, commits);
  const views = aboxViews.releases;
  // Both always settle: a view or terms that can't be read fall back to none.
  const laidOut = aboxViews.current !== undefined && commits.every((commit) => cards.has(commit) && views.has(commit));
  const profile = laidOut ? sharedProfile(aboxViews, commits) : null;
  const viewUnreadable = commits.some((commit) => views.get(commit)?.kind === "unreadable");
  // Results that read with the same view form one group and pool their names, types, name-only statements and links,
  // as before views had releases; a result whose view differs shares nothing with the others (document-view.md).
  const groupOf = useCallback((commit: string) => viewGroup(views.get(commit)), [views]);
  const individualsOf = useMemo(() => {
    const groupOfResult = (result: RegestResult) => groupOf(result.model.slice(result.model.indexOf("@") + 1));
    return new Map(grouped(results, groupOfResult).map((own) => [groupOfResult(own[0] as RegestResult), groupIndividuals(own.flatMap((result) => result.statements), language)] as const));
  }, [results, groupOf, language]);
  // A step that asks to confirm these statements waits until they are laid out.
  useReportShown({ status: laidOut ? "loaded" : "loading" });
  const { byPart, unplaced } = useMemo(() => {
    // Each statement is laid out once, by its project's profile and its model version's terms
    // (AB-5); until both are read, the text shows without them, so nothing jumps when they come.
    if (!laidOut) return { byPart: new Map<string, ShownStatement<PlacedStatement>[]>(), unplaced: [] };
    const layOut = (placed: PlacedStatement) => {
      const terms = cards.get(placed.modelCommit) ?? null;
      const descriptions = describeStatement(placed.statement, individualsOf.get(groupOf(placed.modelCommit)) ?? individuals, (iri) => terms?.has(iri) === true);
      return layOutStatement(descriptions, profileOf(views.get(placed.modelCommit)), (iri) => terms?.get(iri)?.parents ?? []);
    };
    const absorbed = (statements: readonly PlacedStatement[]) => grouped(statements, (placed) => groupOf(placed.modelCommit)).flatMap((own) => absorbNamedIndividuals(own, layOut));
    return {
      byPart: new Map([...placement.parts].map(([segmentPath, statements]) => [segmentPath, saidFirst(absorbed(statements))])),
      unplaced: saidFirst(absorbed(placement.unplaced)),
    };
  }, [placement, laidOut, individuals, individualsOf, groupOf, cards, views]);
  // Every statement key leads to all the keys of the line that shows it.
  const allLines = useMemo(() => [...byPart.values(), unplaced].flat(), [byPart, unplaced]);
  const lineKeys = useMemo(() => new Map(allLines.flatMap((item) => itemKeys(item).map((key) => [key, itemKeys(item)] as const))), [allLines]);
  // Conclusions (Daniel's "erschlossen") leave the parts for their own section after the texts, by the entities
  // coder's one rule (`conclusionsOf`), numbered after the text's statements as in his viewer.
  const conclusions = useMemo(() => (profile === null ? [] : conclusionsOf(allLines, profile.conclusions)), [allLines, profile]);
  const { partLines, unplacedLines, sectionLines } = useMemo(() => {
    const concluded = new Set(conclusions.map((conclusion) => conclusion.line));
    const kept = (items: readonly ShownStatement<PlacedStatement>[]) => items.filter((item) => !concluded.has(item));
    const parts = new Map([...byPart].map(([segmentPath, items]) => [segmentPath, kept(items)] as const));
    const rest = kept(unplaced);
    return { partLines: parts, unplacedLines: rest, sectionLines: [...parts.values(), rest].flat() };
  }, [byPart, unplaced, conclusions]);
  // Statements are numbered in reading order, as in Daniel's viewer. Where the profile shapes a card, only a line
  // that reads as one is a statement; one that only names an entity is not numbered (usability round 3).
  // Each line is numbered and labelled by the view of its own release (DV-4).
  const viewAt = useCallback((commit: string) => profileOf(views.get(commit)), [views]);
  const lines = useMemo(() => [...sectionLines, ...conclusions.map((conclusion) => conclusion.line)].filter((item) => {
    const shape = viewAt(item.shown.modelCommit).statements;
    return item.layout.said.length > 0 && (shape === null || statementCard(nestSaid(item.layout.said)[0], shape) !== null);
  }), [sectionLines, conclusions, viewAt]);
  const numbers = useMemo(() => new Map(lines.map((item, index) => [item.shown.key, index + 1])), [lines]);
  // "#n kind" by statement key: the bars on the text and the references in the sections after it read the same label.
  // Each bar's colour follows its kind's class, the same in every language (usability round 4).
  // A value in one statement that names what another is about reads as that one's label and chooses its line.
  const { statementLabels, statementTones, aboutIn } = useMemo(() => {
    const labelOf = new Map<string, string>();
    const toneOf = new Map<string, string>();
    // What each line is about, by the view group it reads with; `null`: the page's, for the shared sections after it.
    const aboutIn = new Map<string | null, { readonly labelOf: Map<string, string>; readonly keysOf: Map<string, readonly string[]> }>();
    lines.forEach((item, index) => {
      const terms = cards.get(item.shown.modelCommit) ?? null;
      const about = statementCard(nestSaid(item.layout.said)[0], viewAt(item.shown.modelCommit).statements)?.about.individual;
      const classes = about === undefined ? [] : mostSpecificClasses(about.classes, (iri) => terms?.get(iri)?.parents ?? []);
      const label = [`#${String(index + 1)}`, ...classes.map((iri) => termName(iri, terms, language))].join(" ");
      for (const key of itemKeys(item)) {
        if (!labelOf.has(key)) labelOf.set(key, label);
        if (!toneOf.has(key) && classes[0] !== undefined) toneOf.set(key, classes[0]);
      }
      for (const scope of about === undefined ? [] : [null, groupOf(item.shown.modelCommit)]) {
        const own = aboutIn.get(scope) ?? { labelOf: new Map<string, string>(), keysOf: new Map<string, readonly string[]>() };
        aboutIn.set(scope, own);
        if (about === undefined || own.labelOf.has(about.iri)) continue;
        own.labelOf.set(about.iri, label);
        own.keysOf.set(about.iri, itemKeys(item));
      }
    });
    return { statementLabels: labelOf, statementTones: toneOf, aboutIn };
  }, [lines, cards, viewAt, groupOf, language]);
  const marks = useMemo((): EvidenceMark[] => {
    const drawn = results.flatMap((result) => result.statements.flatMap((statement) => statement.evidence
      .filter((span) => span.segment.split("#")[0] === shown)
      .map((span) => ({ key: `${result.source}#${String(statement.number)}`, start: span.start, end: span.end }))));
    // Each span of a numbered statement is drawn as the annotations' labelled bar, "#n kind" (Johannes, 4 Nov 06:51:
    // "the annotation view is a must with the spans, similar to the regest viewer"; 10:46: "I don'T see the spans"), in
    // every part its words cross. Packing and identity belong to the shared annotation layout.
    // Only a numbered statement's own words carry its bar; a name-only record its line absorbs does not (#202 step 2).
    return drawn.map((mark) => {
      const label = numbers.has(mark.key) ? statementLabels.get(mark.key) : undefined;
      if (label === undefined) return mark;
      const tone = statementTones.get(mark.key);
      return { ...mark, label, ...(tone === undefined ? {} : { tone }) };
    });
  }, [results, shown, statementLabels, statementTones, numbers]);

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
  const readability = useRegestReadability();
  const readings = useMemo(() => ({ dates: profile?.dates ?? null, amounts: profile?.amounts ?? null }), [profile]);
  // The regest's header and each text's head (Daniel's render_vita and render_source), from the profile's `texts`.
  const nameOf = useCallback((iri: string) => {
    const terms = [...cards.values()].find((each) => each?.has(iri) === true) ?? null;
    return termName(iri, terms, language);
  }, [cards, language]);
  const facts = useMemo(() => {
    const bySource = new Map<string, ShownStatement<PlacedStatement>[]>();
    for (const [key, items] of byPart) {
      const path = placement.sourcePaths.get(key) ?? key;
      bySource.set(path, [...bySource.get(path) ?? [], ...items]);
    }
    return profile === null ? new Map<string, TextFacts>() : partFacts(bySource, profile, (iri) => [...cards.values()].find((each) => each?.has(iri) === true)?.get(iri)?.parents ?? [], language);
  }, [byPart, placement, profile, cards, language]);
  const summary = useMemo(() => regestSummary(Math.max(sourceTextCount(document.segments), 1), lines, facts), [document.segments, lines, facts]);
  const heads = useMemo(() => new Map([...facts].map(([segmentPath, fact]) => [segmentPath, <TextHead key={segmentPath} facts={fact} nameOf={nameOf} />] as const)), [facts, nameOf]);
  // A value names a line of its own view's group; the shared sections after the text name any line of the page.
  const labelsIn = (scope: string | null) => aboutIn.get(scope)?.labelOf ?? new Map<string, string>();
  const choose = (scope: string | null, about: string) => { focus.onSelect(aboutIn.get(scope)?.keysOf.get(about) ?? []); };
  const references = { labelOf: labelsIn(null), onChoose: (about: string) => { choose(null, about); } };
  const statementsOf = (key: string, items: typeof unplaced) => <PartStatements key={key} items={items} cards={cards} focus={focus} askInProject={askInProject} extra={statementExtra} numbers={numbers} shape={profile?.statements ?? null} readings={readings} references={references} views={(commit) => ({ profile: viewAt(commit), references: { labelOf: labelsIn(groupOf(commit)), onChoose: (about: string) => { choose(groupOf(commit), about); } } })} />;
  return (
    <div ref={container} onKeyDown={(event) => { if (event.key === "Escape") setSelected(null); }}>
      <DetailLevelContext.Provider value={readability.level}>
      <RegestHeader summary={profile === null || lines.length === 0 ? null : summary} {...readability} />
      {/* An invalid or unreadable view says so once; the document still reads, generically (DV-5). */}
      {viewUnreadable ? <p className="app-notice-warning rounded p-2 text-sm" role="status">{t("sources.document.regest.viewUnreadable")}</p> : null}
      <DocumentParts
        segmentLinks={segmentLinks}
        projected={partNames !== undefined}
        names={partNames}
        heads={heads}
        document={document}
        annotations={annotations}
        showEntityAnnotations={readability.entities}
        evidence={marks.length === 0 ? null : { marks, ...focus }}
        asides={new Map([...partLines].map(([segmentPath, items]) => [segmentPath, statementsOf(segmentPath, items)]))}
        askInProject={askInProject}
        askWith={askWith}
      />
      {unplacedLines.length === 0 ? null : (
        <section className="space-y-1 py-3">
          <h4 className="app-label text-xs">{t("sources.document.regest.unplaced")}</h4>
          {statementsOf("unplaced", unplacedLines)}
        </section>
      )}
      {profile === null ? null : (
        <RegestSections
          document={shown}
          lines={sectionLines}
          conclusions={conclusions}
          labels={statementLabels}
          numbers={numbers}
          focus={focus}
          profile={profile}
          cards={cards}
          individuals={individuals}
          placement={placement}
          askInProject={askInProject}
          references={references}
          extra={statementExtra}
          readings={readings}
          partNames={partNames}
        />
      )}
      </DetailLevelContext.Provider>
    </div>
  );
}

/** `items` in groups by `keyOf`, each in its order, the groups in the order they first appear. */
function grouped<T>(items: readonly T[], keyOf: (item: T) => string): T[][] {
  const groups = new Map<string, T[]>();
  for (const item of items) groups.set(keyOf(item), [...(groups.get(keyOf(item)) ?? []), item]);
  return [...groups.values()];
}
