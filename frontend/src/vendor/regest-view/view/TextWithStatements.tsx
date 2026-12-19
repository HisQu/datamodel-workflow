import { Fragment, memo, startTransition, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import AnchorWarning, { RecordedWords } from "./AnchorWarning";
import { conclusionsOf } from "./conclusions/regestConclusions";
import PartStatements, { type StatementExtra } from "./PartStatements";
import { nameInDocument, partFacts, regestSummary, sourceTextCount, type TextFacts } from "./regestFacts";
import RegestHeader, { PartEntityBox, RegestOpening, TextHead } from "./RegestHeader";
import RegestSections from "./RegestSections";
import StatementsSection from "./StatementsSection";
import type { EntityExtra } from "./entities/EntityCards";
import { documentEntities, entityKey, entityOfKey, groupTitle } from "./entities/regestEntities";
import { clauseLinks, clauseReadings, withoutReadClauses } from "./clauseReadings";
import { entityPartsShown, useRegestReadability } from "./useRegestReadability";
import { useAddressedKey, useRegestJumps } from "./regestJumps";
import { isLaidOut, itemKeys, modelCommits, regestParts, wordsOf, type PlacedStatement, type RegestResult } from "./regestParts";
import { RegestActionsContext, type RegestActions } from "../actions";
import { type AboxViews, displayKeyOf, type EvidenceMark, kindName, type MarkedTextProps, orderedLabels, sentenceCase, termName, type ViewDocument } from "../host";
import { commitOf, individualsByView, termCardsOf, type ServedRegestView } from "../servedView";
import { DetailLevelContext } from "../statements/detailLevel";
import { statementCard } from "../statements/statementCard";
import { absorbNamedIndividuals, classesAbove, describeStatement, type EntityGroupShape, type Individual, layOutStatement, mentionEntities, mostSpecificClasses, nestSaid, saidFirst, type ShownStatement } from "../statements/statementModel";
import { profileOf, sharedProfile, viewGroup } from "../statements/viewReads";

interface TextWithStatementsProps {
  readonly document: ViewDocument;
  /**
   * The statements drawn, as D serves them (`dmw-regest-view/2`): what each says, the individuals it is about and the
   * terms it uses; evidence on other documents or versions is not served on this one.
   */
  readonly regest: ServedRegestView;
  /** Whether its results are accepted; a proposal's statements are drawn apart (F154). */
  readonly accepted: boolean;
  /** The views those versions' releases bind, and the project's current one (document-view.md DV-4), as the page read them. */
  readonly views: AboxViews;
  /** What the page does when a reader opens a term, asks about or corrects a statement; absent, none of them. */
  readonly actions?: RegestActions;
  /**
   * The text with its parts and marks, as the page that shows the view draws it (the host's marked text): the view
   * hands it its marks, part names and asides; the page adds what it shows on the text besides, such as an annotation
   * set and asking about a selection.
   */
  readonly text: (props: MarkedTextProps) => ReactNode;
  /** What a statement's line also shows, such as the parts of a vita it came from, with those it shows by a value (`StatementExtra`). */
  readonly statementExtra?: StatementExtra;
  /** What each entity's card also shows, and under each of its mentions (`EntityExtra`). */
  readonly entityExtra?: EntityExtra;
  /**
   * A reading round's order (the owner, 15 and 16 Dec): the texts alone, then the entities, then each part's statements
   * under its name; without, each part's statements under its text and the entities after them (Daniel's order).
   */
  readonly entitiesFirst?: boolean;
  /** What stands at the foot of the pinned control row, while the text is pinned: a host's own pinned text. */
  readonly pinnedExtra?: ReactNode;
  /** Part names for a text read from its graph, whose part keys are not addresses to show or open. */
  readonly partNames?: ReadonlyMap<string, string>;
  /** For such a text, the document segment each part is, by its key, where it is one (#104). */
  readonly partPaths?: ReadonlyMap<string, string>;
  /**
   * What shows with the text: the statements (their marks and cards), the annotation set alone on the text, or
   * `after` after it, as the Documents page switches them (document-view.md §1). The text stays mounted either way,
   * so it keeps its place.
   */
  readonly representation?: "statements" | "annotations" | "questions";
  /** What follows the text's first part where neither statements nor annotations do, such as its questions. */
  readonly after?: ReactNode;
  /**
   * The key the address names (a statement's or `entity:<iri>`), chosen and revealed once laid out; `onTarget` follows
   * each choice, with `jump` where the reader jumped to it: a step of its own in the page's history (#266).
   */
  readonly target?: string | null;
  readonly onTarget?: (key: string | null, jump: boolean) => void;
  /** What shows with the text and its own actions, first in the reading's control row. */
  readonly controls?: ReactNode;
  /** Whether the page warns about anchors whose words could not be placed, each leading to its card. */
  readonly anchorWarnings?: boolean;
}

/**
 * A document's text with the statements about it (O-1), for every page that shows instance data:
 * the Documents page, a result's page and its review steps (F154: one view, before and after
 * acceptance). The text shows once, part by part; each statement follows the part that holds
 * most of its words, once (`absorbNamedIndividuals`); one with no words in this text follows it.
 * Pointing at a statement or its words highlights both; clicking keeps them highlighted and
 * brings the other side into view; Escape lets go.
 * It renders again only when what it shows changes, not with the page around it: a Run's live progress renders the
 * page many times a second (#260).
 */
function TextWithStatements({ document, regest, accepted, views: aboxViews, actions = NO_ACTIONS, text, statementExtra, entityExtra, entitiesFirst = false, pinnedExtra = null, partNames, partPaths, representation = "statements", after, target = null, onTarget, anchorWarnings = false, controls = null }: TextWithStatementsProps) {
  const { t, i18n } = useTranslation();
  const [pointed, setPointed] = useState<readonly string[] | null>(null);
  const container = useRef<HTMLDivElement>(null);
  const choice = useRegestJumps(container, actions, onTarget);
  const { selected, choose, landOn, reveal } = choice;
  // A chosen entity's words are marked, whatever the reader chose to show (#267): the reader's choice stays theirs.
  const chosenEntities = useMemo(() => new Set((selected ?? []).flatMap((key) => entityOfKey(key) ?? [])), [selected]);
  const language = i18n.resolvedLanguage ?? "en";
  const results = useMemo(() => regest.results.map((result): RegestResult => ({ ...result, accepted })), [regest, accepted]);
  const placement = useMemo(() => regestParts(document.segments, results), [document.segments, results]);
  const commits = useMemo(() => modelCommits(results), [results]);
  // The terms each data-model version names, as D served them with the statements.
  const cards = useMemo(() => termCardsOf(regest), [regest]);
  // Each result reads with the view its own release binds, else the project's current one (DV-4).
  const views = aboxViews.releases;
  const laidOut = isLaidOut(commits, aboxViews);
  const profile = laidOut ? sharedProfile(aboxViews, commits) : null;
  // D pools the individuals of the results that read with one view, named without the view's notes; a result whose
  // view differs shares nothing with the others (document-view.md). The page's own list names each one once.
  const pools = useMemo(() => individualsByView(regest), [regest]);
  const individuals = useMemo(() => {
    const once = new Map<string, Individual>();
    for (const [key, individual] of [...pools.values()].flatMap((pool) => [...pool])) if (!once.has(key)) once.set(key, individual);
    return [...once.values()];
  }, [pools]);
  const viewUnreadable = commits.some((commit) => views.get(commit)?.kind === "unreadable");
  // Results that read with the same view form one group and pool their name-only statements and links.
  const groupOf = useCallback((commit: string) => viewGroup(views.get(commit)), [views]);
  // Their individuals pool as they are laid out, by the view the page reads them with: D pools by the view a release
  // binds, and a release that binds none reads here with the project's current one.
  const groupPools = useMemo(() => {
    const byGroup = new Map<string, Map<string, Individual>>();
    for (const result of results) {
      const pool = byGroup.get(groupOf(commitOf(result.model))) ?? new Map<string, Individual>();
      byGroup.set(groupOf(commitOf(result.model)), pool);
      for (const [key, individual] of pools.get(result.view) ?? []) if (!pool.has(key)) pool.set(key, individual);
    }
    return byGroup;
  }, [results, pools, groupOf]);
  // The entity each mention stands for, by the path of the view the group reads with, over all its results' statements.
  const groupMentions = useMemo(() => {
    const statements = grouped(results, (result) => groupOf(commitOf(result.model)));
    return new Map(statements.map((own) => {
      const commit = commitOf(own[0]?.model ?? "");
      const view = profileOf(views.get(commit));
      return [groupOf(commit), mentionEntities(own.flatMap((result) => result.statements), view.mentionPath ?? [], view.mentionSuccessor)] as const;
    }));
  }, [results, groupOf, views]);
  const { byPart, unplaced } = useMemo(() => {
    // Each statement is laid out once, by its project's profile and its model version's terms
    // (AB-5); until both are read, the text shows without them, so nothing jumps when they come.
    if (!laidOut) return { byPart: new Map<string, ShownStatement<PlacedStatement>[]>(), unplaced: [] };
    const layOut = (placed: PlacedStatement) => {
      const terms = cards.get(placed.modelCommit) ?? null;
      const descriptions = describeStatement(placed.statement, groupPools.get(groupOf(placed.modelCommit)) ?? NO_INDIVIDUALS, groupMentions.get(groupOf(placed.modelCommit)));
      return layOutStatement(descriptions, profileOf(views.get(placed.modelCommit)), (iri) => terms?.get(iri)?.parents ?? []);
    };
    const shown = (statements: readonly PlacedStatement[]) => grouped(statements, (placed) => groupOf(placed.modelCommit)).flatMap((own) => absorbNamedIndividuals(own, layOut));
    return {
      byPart: new Map([...placement.parts].map(([segmentPath, statements]) => [segmentPath, saidFirst(shown(statements))])),
      unplaced: saidFirst(shown(placement.unplaced)),
    };
  }, [placement, laidOut, groupPools, groupMentions, groupOf, cards, views]);
  const allLines = useMemo(() => [...byPart.values(), unplaced].flat(), [byPart, unplaced]);
  // Where the profile shapes a card, only a line that reads as one is a statement; one that only names an entity is not
  // numbered (usability round 3). Each line reads by the view of its own release (DV-4).
  const viewAt = useCallback((commit: string) => profileOf(views.get(commit)), [views]);
  const isStatement = useCallback((item: ShownStatement<PlacedStatement>) => {
    const shape = viewAt(item.shown.modelCommit).statements;
    return item.layout.said.length > 0 && (shape === null || statementCard(nestSaid(item.layout.said)[0], shape) !== null);
  }, [viewAt]);
  // Conclusions (Daniel's "erschlossen") leave the parts for their own section after the texts, by the entities
  // coder's one rule (`conclusionsOf`), numbered after the text's statements as in his viewer. A passage read as a
  // clause leaves them too: it is a mark and its statements' link rows, never a card (`clauseReadings`).
  const conclusions = useMemo(() => (profile === null ? [] : conclusionsOf(allLines, profile.conclusions, isStatement)), [allLines, profile, isStatement]);
  const clauses = useMemo(() => (profile === null ? [] : clauseReadings(allLines, isStatement, profile.statements?.clause ?? null, profile.conclusions?.premises ?? null)), [allLines, profile, isStatement]);
  // Every statement key leads to all the keys of the line that shows it; a clause's passage to its owners first.
  const lineKeys = useMemo(() => new Map<string, readonly string[]>([
    ...allLines.flatMap((item) => itemKeys(item).map((key) => [key, itemKeys(item)] as const)),
    ...clauses.map((reading) => [reading.line.shown.key, [...reading.owners, reading.line.shown.key]] as const),
  ]), [allLines, clauses]);
  const { partLines, unplacedLines, sectionLines } = useMemo(() => {
    const apart = new Set([...conclusions, ...clauses].map((each) => each.line));
    // A clause its owner's link row names reads there once, not again as a row of the owner's card.
    const kept = (items: readonly ShownStatement<PlacedStatement>[]) => items.filter((item) => !apart.has(item)).map((item) => withoutReadClauses(item, clauses, profile?.statements?.clause ?? null));
    const parts = new Map([...byPart].map(([segmentPath, items]) => [segmentPath, kept(items)] as const));
    const rest = kept(unplaced);
    return { partLines: parts, unplacedLines: rest, sectionLines: [...parts.values(), rest].flat() };
  }, [byPart, unplaced, conclusions, clauses, profile]);
  // Reading order determines card positions. During review the numbers remain those of the result.
  const lines = useMemo(() => [...sectionLines, ...conclusions.map((conclusion) => conclusion.line)].filter(isStatement), [sectionLines, conclusions, isStatement]);
  // A class's parents from the first model version shown that knows it.
  const parentsOf = useCallback((iri: string) => [...cards.values()].find((terms) => terms.has(iri))?.get(iri)?.parents ?? [], [cards]);
  // The colour of a family the view gives a kind (Daniel's: events in one, states in another); none, DMW's own per kind.
  const familyColour = useCallback((classes: readonly string[]) => {
    const all = [...classes, ...classesAbove(classes, parentsOf)];
    return profile?.families?.find((family) => family.classes.some((iri) => all.includes(iri)))?.colour;
  }, [profile, parentsOf]);
  // A mark and its card read alike: its number across the whole document, then the card's kind ("#2 Vakanz"), as in
  // Daniel's viewer (corrected 25 Nov against his page); never a bare number. A line of no known kind reads
  // "Statement n". Each line is numbered and labelled by the view of its own release (DV-4). Each bar's colour follows its kind's class, the same in every
  // language (usability round 4). A value in one statement that names what another is about reads as that one's label
  // and chooses its line.
  const { numbers, statementLabels, statementKinds, statementTones, statementColours, aboutIn } = useMemo(() => {
    const kinds = lines.map((item) => {
      const terms = cards.get(item.shown.modelCommit) ?? null;
      const main = nestSaid(item.layout.said)[0];
      const about = statementCard(main, viewAt(item.shown.modelCommit).statements)?.about.individual;
      // The kind its card shows: what a shaped card is about, else what the line's first description describes.
      const shown = about ?? main?.individual;
      const classesOf = (individual: typeof shown) => individual === undefined ? [] : mostSpecificClasses(individual.classes, (iri) => terms?.get(iri)?.parents ?? []);
      const classes = classesOf(shown);
      // A line that is only evidence, such as a mention, is named by what its evidence is ("#13 Explicit mention"), never
      // a bare "Statement 13" (reading rounds, 15 Dec); its colour stays the evidence's.
      const named = shown === undefined ? classesOf(item.layout.evidence[0]?.individual) : classes;
      // A kind is named with a capital, as Daniel's viewer names every kind (`cap`).
      return { about, classes, kind: named.map((iri) => kindName(iri, terms, language)).join(" "), colour: shown === undefined ? undefined : familyColour(shown.classes) };
    });
    // The number each line's card shows, by statement key.
    const numberOf = new Map<string, number>();
    const labelOf = new Map<string, string>();
    const kindOf = new Map<string, string>();
    const toneOf = new Map<string, string>();
    const colourOf = new Map<string, string>();
    // What each line is about, by the view group it reads with; `null`: the page's, for the shared sections after it.
    const aboutIn = new Map<string | null, { readonly labelOf: Map<string, string>; readonly keysOf: Map<string, readonly string[]> }>();
    lines.forEach((item, index) => {
      const { about, classes, kind, colour } = kinds[index] ?? { about: undefined, classes: [], kind: "", colour: undefined };
      const number = index + 1;
      const label = kind === "" ? t("sources.document.regest.statementNumbered", { number }) : `#${String(number)} ${kind}`;
      numberOf.set(item.shown.key, number);
      if (kind !== "") kindOf.set(item.shown.key, kind);
      for (const key of itemKeys(item)) {
        if (!labelOf.has(key)) labelOf.set(key, label);
        if (!toneOf.has(key) && classes[0] !== undefined) toneOf.set(key, classes[0]);
        if (!colourOf.has(key) && colour !== undefined) colourOf.set(key, colour);
      }
      for (const scope of about === undefined ? [] : [null, groupOf(item.shown.modelCommit)]) {
        const own = aboutIn.get(scope) ?? { labelOf: new Map<string, string>(), keysOf: new Map<string, readonly string[]>() };
        aboutIn.set(scope, own);
        if (about === undefined || own.labelOf.has(about.iri)) continue;
        own.labelOf.set(about.iri, label);
        own.keysOf.set(about.iri, itemKeys(item));
      }
    });
    return { numbers: numberOf, statementLabels: labelOf, statementKinds: kindOf, statementTones: toneOf, statementColours: colourOf, aboutIn };
  }, [lines, cards, viewAt, groupOf, language, t, familyColour]);
  // A clause's kind, as its passage's mark and its link rows name it ("Non-Obstanz").
  const clauseKind = useCallback((clause: Individual) => mostSpecificClasses(clause.classes, parentsOf).map((iri) => kindName(iri, [...cards.values()].find((terms) => terms.has(iri)) ?? null, language)).join(" "), [parentsOf, cards, language]);
  // An entity's kind as its marks name it: the class its group gathers it by ("Pfründe"), as Daniel's marks do.
  const entityKind = useCallback((individual: Individual, shape: EntityGroupShape | null) => {
    const all = [...individual.classes, ...classesAbove(individual.classes, parentsOf)];
    const by = shape?.classes.find((iri) => all.includes(iri));
    return by === undefined ? clauseKind(individual) : kindName(by, [...cards.values()].find((terms) => terms.has(by)) ?? null, language);
  }, [parentsOf, clauseKind, cards, language]);
  const links = useMemo(() => clauseLinks(clauses, clauseKind, { partOf: t("sources.document.regest.partOf"), of: t("sources.document.regest.of") }), [clauses, clauseKind, t]);
  const readability = useRegestReadability();
  // Entity marks go by part (#265): a mention's words in each text part they cross, clipped to it as the text draws them,
  // under the part its head names.
  const piecesIn = useCallback((span: { readonly start: number; readonly end: number }) => document.segments.flatMap((segment) => {
    const start = Math.max(span.start, segment.start), end = Math.min(span.end, segment.end);
    return start < end ? [{ part: placement.sourcePaths.get(displayKeyOf(segment)) ?? segment.segmentPath, start, end }] : [];
  }), [document.segments, placement]);
  const textParts = useMemo(() => [...new Set(placement.sourcePaths.values())], [placement]);
  // The document's entities, each listing the numbered statements about it; one with neither words here nor such a
  // statement, such as a record's identification target, has no card (Daniel's cards are of attested entities).
  // The page shares one profile here (`sharedProfile`), so its groups' mentions read as one.
  const entityOf = useMemo(() => new Map([...groupMentions.values()].flatMap((mentions) => [...mentions])), [groupMentions]);
  const entityGroupsShown = useMemo(() => (profile === null ? [] : documentEntities({ lines: [...sectionLines, ...conclusions.map((conclusion) => conclusion.line)], individuals, placement, profile, parentsOf, entityOf }))
    .map((group) => ({ ...group, cards: group.cards.map((card) => ({ ...card, statements: card.statements.filter((key) => numbers.has(key)) })).filter((card) => card.mentions.length + card.statements.length > 0) }))
    .filter((group) => group.cards.length > 0), [sectionLines, conclusions, individuals, placement, profile, parentsOf, numbers, entityOf]);
  const marks = useMemo((): EvidenceMark[] => {
    // A conclusion has no words of its own: its premises' marks stand for it, as in Daniel's viewer.
    const concluded = new Set(conclusions.flatMap((conclusion) => itemKeys(conclusion.line)));
    const read = new Map(clauses.map((reading) => [reading.line.shown.key, reading]));
    const drawn = results.flatMap((result) => result.statements.flatMap((statement) => concluded.has(`${result.source}#${String(statement.number)}`) ? [] : wordsOf(statement)
      .map((span) => ({ key: `${result.source}#${String(statement.number)}`, start: span.start, end: span.end }))));
    // Each span of a numbered statement is drawn as the annotations' labelled bar, its card's label (Johannes, 4 Nov 06:51:
    // "the annotation view is a must with the spans, similar to the regest viewer"; 10:46: "I don'T see the spans"), in
    // every part its words cross. Packing and identity belong to the shared annotation layout.
    // Only a numbered statement's own words carry its bar; a name-only record its line absorbs does not (#202 step 2).
    // A clause's passage carries its own, naming its statements ("Non-Obstanz zu Aussage #1").
    const statementMarks = drawn.map((mark): EvidenceMark => {
      const reading = read.get(mark.key);
      if (reading !== undefined) {
        const label = t("sources.document.regest.clauseOf", { kind: clauseKind(reading.clause), numbers: reading.owners.map((owner) => `#${String(numbers.get(owner) ?? "")}`).join(", ") });
        const colour = familyColour(reading.clause.classes);
        // Drawn as a bracket, apart from the statements' lines (document-view.md A5); never a fill (A2).
        return { ...mark, label, tone: reading.clause.iri, shape: "bracket", ...(colour === undefined ? {} : { colour }) };
      }
      const label = numbers.has(mark.key) ? statementLabels.get(mark.key) : undefined;
      if (label === undefined) return mark;
      const tone = statementTones.get(mark.key);
      const colour = statementColours.get(mark.key);
      return { ...mark, label, ...(tone === undefined ? {} : { tone }), ...(colour === undefined ? {} : { colour }) };
    });
    // With entity annotation on, each mention of an entity carries its kind's mark in its group's colour, alongside
    // the statements' (A4); every mention of one entity leads to its one card.
    const entityMarks = entityGroupsShown.flatMap((group) => group.cards.flatMap((card) => card.spans.flatMap(piecesIn).filter((piece) => readability.entityParts.has(piece.part) || chosenEntities.has(card.individual.iri)).map((piece): EvidenceMark => ({
      key: entityKey(card.individual.iri), start: piece.start, end: piece.end, label: entityKind(card.individual, group.shape), tone: entityKind(card.individual, group.shape), ...(group.shape?.colour == null ? {} : { colour: group.shape.colour }),
    }))));
    return [...statementMarks, ...entityMarks];
  }, [results, statementLabels, statementTones, statementColours, numbers, conclusions, clauses, clauseKind, entityKind, familyColour, t, readability.entityParts, chosenEntities, piecesIn, entityGroupsShown]);

  const linesOf = (keys: readonly string[]) => [...new Set(keys.flatMap((key) => lineKeys.get(key) ?? [key]))];
  const focus = {
    highlighted: new Set(pointed ?? selected ?? []),
    selected: new Set(selected ?? []),
    // Pointing only previews: on a dense regest its highlight waits for the pointer and scrolling, not they for it (#260).
    onPoint: (keys: readonly string[] | null) => { startTransition(() => { setPointed(keys === null ? null : linesOf(keys)); }); },
    onSelect: (keys: readonly string[]) => {
      const lines = linesOf(keys);
      const chosen = selected !== null && lines.every((key) => selected.includes(key));
      // An entity's mark leads to its card in the entity overview, also once its entity is chosen (#266).
      const entity = lines.every((key) => entityOfKey(key) !== null) ? entityOfKey(lines[0] ?? "") : null;
      if (entity !== null) {
        choose(lines, !chosen);
        requestAnimationFrame(() => { landOn(container.current?.querySelector(`[data-entity=${JSON.stringify(entity)}]`), "start", true); });
      } else if (chosen) {
        choose(null);
      } else {
        // A statement's leads to its card and its words.
        choose(lines, true);
        reveal(lines);
      }
    },
  };

  /** Jumps to the statement, unlike `onSelect` never letting it go, and reveals both sides. */
  const show = (keys: readonly string[], focusWords = false) => {
    const lines = linesOf(keys);
    if (selected === null || !lines.every((key) => selected.includes(key))) choose(lines, true);
    reveal(lines, focusWords);
  };
  const revealWords = (keys: readonly string[]) => { show(keys, true); };
  // The key the address names, a statement's or an entity's on the page; one no longer on it names nothing here.
  const entityIris = useMemo(() => new Set(entityGroupsShown.flatMap((group) => group.cards.map((card) => card.individual.iri))), [entityGroupsShown]);
  useAddressedKey(target === null || !laidOut ? null : lineKeys.has(target) || entityIris.has(entityOfKey(target) ?? "") ? linesOf([target]) : [], choice);
  const readings = useMemo(() => ({ dates: profile?.dates ?? null, amounts: profile?.amounts ?? null }), [profile]);
  // The regest's header and each text's head (Daniel's render_vita and render_source), from the profile's `texts`.
  const nameOf = useCallback((iri: string) => {
    const terms = [...cards.values()].find((each) => each.has(iri)) ?? null;
    return termName(iri, terms, language);
  }, [cards, language]);
  const facts = useMemo(() => {
    const bySource = new Map<string, ShownStatement<PlacedStatement>[]>();
    for (const [key, items] of byPart) {
      const path = placement.sourcePaths.get(key) ?? key;
      bySource.set(path, [...bySource.get(path) ?? [], ...items]);
    }
    return profile === null ? new Map<string, TextFacts>() : partFacts(bySource, profile, (iri) => [...cards.values()].find((each) => each.has(iri))?.get(iri)?.parents ?? [], language);
  }, [byPart, placement, profile, cards, language]);
  const summary = useMemo(() => regestSummary(Math.max(sourceTextCount(document.segments), 1), lines, facts), [document.segments, lines, facts]);
  const textHeads = useMemo(() => new Map([...facts].map(([segmentPath, fact]) => [segmentPath, <TextHead key={segmentPath} facts={fact} nameOf={nameOf} />] as const)), [facts, nameOf]);
  // Each text named as the data names it, where the view says which individuals are texts (Daniel's source heads); a part
  // the data names not keeps the name its caller gives it (a projection's kind and number).
  const textNames = useMemo(() => new Map([...(partNames ?? []), ...[...facts].flatMap(([segmentPath, fact]) => (fact.name === null ? [] : [[segmentPath, fact.name] as const]))]), [partNames, facts]);
  // The whole document's name heads the page where the view names its class (a vita); with it, the counts and the jumps.
  const documentName = useMemo(() => {
    const classes = profile?.texts?.document ?? [];
    return individuals.find((individual) => [...individual.classes, ...classesAbove(individual.classes, parentsOf)].some((iri) => classes.includes(iri)))?.name ?? null;
  }, [profile, individuals, parentsOf]);
  // A value names a line of its own view's group; the shared sections after the text name any line of the page.
  const labelsIn = (scope: string | null) => aboutIn.get(scope)?.labelOf ?? new Map<string, string>();
  const chooseAbout = (scope: string | null, about: string) => { focus.onSelect(aboutIn.get(scope)?.keysOf.get(about) ?? []); };
  const entityKinds = new Map(entityGroupsShown.flatMap((group) => group.cards.map((card) => [card.individual.iri, entityKind(card.individual, group.shape)] as const)));
  const entityKindOf = (iri: string) => entityKinds.get(iri);
  // A name with a card, or a part named in a card, leads there (Daniel's underlined names).
  const leadTo = (selector: string) => { landOn(container.current?.querySelector(selector), "start", true); };
  const partOfName = new Map([...textNames].map(([segmentPath, name]) => [nameInDocument(name, documentName), `segment-${segmentPath}`] as const));
  // A linked entity in a card leads to its words in the text and their mark (#267), drawn while it is chosen even where
  // the reader turned entity annotation off, which stays their choice; an entity with no words here, to its card.
  const onEntity = (iri: string) => {
    const key = entityKey(iri);
    choose([key], !(selected?.includes(key) ?? false));
    requestAnimationFrame(() => {
      const root = container.current;
      const words = root?.querySelector(`[data-evidence-keys~=${JSON.stringify(key)}]`);
      landOn(words ?? root?.querySelector(`[data-entity=${JSON.stringify(iri)}]`), "center", words == null);
      root?.querySelector<HTMLElement>(`[data-annotation-id^=${JSON.stringify(`evidence:${key}:`)}]`)?.focus({ preventScroll: true });
    });
  };
  const leads = { entityKind: entityKindOf, onEntity, onPart: (name: string) => { const target = partOfName.get(name); if (target !== undefined) leadTo(`[id=${JSON.stringify(target)}]`); } };
  const references = { labelOf: labelsIn(null), onChoose: (about: string) => { chooseAbout(null, about); }, ...leads };
  // Where each entity is mentioned, by part, and where each statement stands: a participant its own text doesn't name
  // says which other texts do (S6).
  const mentionedIn = new Map(entityGroupsShown.flatMap((group) => group.cards.map((card) => [card.individual.iri, new Set(card.mentions.flatMap((mention) => (mention.segmentPath === null ? [] : [mention.segmentPath])))] as const)));
  const partOfStatement = new Map([...placement.parts].flatMap(([key, placed]) => placed.map((statement) => [statement.key, placement.sourcePaths.get(key) ?? key] as const)));
  const namedIn = (key: string, actor: string) => {
    const parts = mentionedIn.get(actor), own = partOfStatement.get(key);
    return parts === undefined || own === undefined || parts.has(own) ? [] : [...parts].flatMap((path) => { const name = textNames.get(path); return name === undefined ? [] : [nameInDocument(name, documentName)]; });
  };
  const refOf = (key: string) => { const number = numbers.get(key), kind = statementKinds.get(key); return number === undefined || kind === undefined ? undefined : { number, kind }; };
  const linked = { rows: (key: string) => links.get(key) ?? [], labelOf: (key: string) => statementLabels.get(key) ?? key, refOf, colourOf: (key: string) => statementColours.get(key), namedIn };
  const statementsOf = (key: string, items: typeof unplaced, extra = statementExtra) => <PartStatements key={key} items={items} cards={cards} focus={focus} onRevealWords={revealWords} extra={extra} numbers={numbers} shape={profile?.statements ?? null} readings={readings} references={references} links={linked} views={(commit) => ({ profile: viewAt(commit), references: { labelOf: labelsIn(groupOf(commit)), onChoose: (about: string) => { chooseAbout(groupOf(commit), about); }, ...leads } })} />;
  // A text the view names with no statement says so, as Daniel's page does ("Keine Aussagen.").
  const asides = new Map(document.segments.filter((segment) => profile?.texts != null && segment.text.trim() !== "").map((segment) => [displayKeyOf(segment), <p key="none" className="app-text-muted text-sm">{t("sources.document.regest.noStatements")}</p>] as const));
  for (const [segmentPath, items] of partLines) if (items.some(isStatement) || !asides.has(segmentPath)) asides.set(segmentPath, statementsOf(segmentPath, items));
  // Annotations: the set alone on the text, without statement marks, cards or their header (document-view.md §1).
  const withStatements = representation === "statements";
  // A reading round's statements, after the entities (`StatementsSection`).
  const statementParts = entitiesFirst && withStatements ? [...partLines].filter(([, items]) => items.some(isStatement)).map(([key]) => key) : [];
  // The jump line names the page's parts in the page's order.
  const jumps = [...textNames].map(([segmentPath, name]) => ({ target: `segment-${segmentPath}`, name: nameInDocument(name, documentName) }));
  const conclusionsJump = conclusions.length === 0 ? [] : [{ target: "regest-conclusions", name: t("sources.document.conclusions.title") }];
  if (!entitiesFirst) jumps.push(...conclusionsJump);
  const entityTitles = entityGroupsShown.map(({ shape }) => groupTitle(shape, language, (iri) => sentenceCase(nameOf(iri))) ?? t("sources.document.entities.other"));
  if (entityTitles.length > 0) jumps.push({ target: "regest-entities", name: [...new Set(entityTitles)].join(", ") });
  if (statementParts.length > 0) jumps.push({ target: "regest-statements", name: t("sources.document.added.statements") });
  if (entitiesFirst) jumps.push(...conclusionsJump);
  // Each part with entity words has its own entity box in its head (#265: "per subentry"); the row's box is the master.
  const entityLayer = orderedLabels(profile?.entityLayer ?? [], language)[0]?.value;
  const { entityParts, onEntityParts } = readability;
  const heads = useMemo(() => {
    const entityWordsIn = new Set(entityGroupsShown.flatMap((group) => group.cards.flatMap((card) => card.spans.flatMap((span) => piecesIn(span).map((piece) => piece.part)))));
    return !withStatements || entityWordsIn.size === 0 ? textHeads : new Map([...new Set([...textHeads.keys(), ...entityWordsIn])].map((segmentPath) => [segmentPath, <Fragment key={segmentPath}>
      {entityWordsIn.has(segmentPath) ? <PartEntityBox checked={entityParts.has(segmentPath)} onToggle={() => { onEntityParts({ kind: "part", part: segmentPath }); }} label={entityLayer} part={textNames.get(segmentPath)} /> : null}
      {textHeads.get(segmentPath)}
    </Fragment>] as const));
  }, [entityGroupsShown, piecesIn, withStatements, textHeads, entityParts, onEntityParts, entityLayer, textNames]);
  const pinned = withStatements && readability.pinned;
  // The pinned text stands under the row, by the row's height as it wraps.
  const controlRow = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const row = controlRow.current, root = container.current;
    if (!pinned || row === null || root === null) return;
    const observer = new ResizeObserver(() => { root.style.setProperty("--regest-controls", `${String(row.offsetHeight)}px`); });
    observer.observe(row);
    return () => { observer.disconnect(); };
  }, [pinned]);
  // A card whose words have no place in the text shows the words its anchors recorded (S1).
  const unplacedExtra: StatementExtra = (statement, absorbed) => <><RecordedWords anchors={statement.statement.anchors} />{statementExtra?.(statement, absorbed)}</>;
  const anchors = useMemo(() => new Map(results.flatMap((result) => result.statements.map((statement) => [`${result.source}#${String(statement.number)}`, statement.anchors] as const))), [results]);
  // The conclusions and the entities after the texts (Daniel's order), or between the texts and the statements.
  const sections = (only?: "conclusions" | "entities") => (profile === null || !withStatements ? null : (
    <RegestSections only={only} entityExtra={entityExtra} lines={sectionLines} conclusions={conclusions} labels={statementLabels} numbers={numbers} focus={focus} profile={profile}
      cards={cards} groups={entityGroupsShown} references={references} extra={statementExtra} readings={readings} partNames={textNames.size > 0 ? textNames : undefined} links={linked} />
  ));
  return (
    <RegestActionsContext.Provider value={actions}>
    <div ref={container} onKeyDown={(event) => { if (event.key === "Escape") choose(null); }}>
      <DetailLevelContext.Provider value={readability.level}>
      {/* Pinned, the control row stays at the top, and the text part under it (#261). */}
      <div ref={controlRow} className={pinned ? "app-regest-controls" : undefined}>
        <RegestHeader leading={controls} statements={withStatements} summary={profile === null || lines.length === 0 || documentName !== null ? null : summary} entityLayer={entityLayer}
          level={readability.level} onLevel={readability.onLevel} pinned={readability.pinned} onPinned={readability.onPinned}
          entities={entityPartsShown(readability.entityParts, textParts)} onEntities={() => { readability.onEntityParts({ kind: "master", parts: textParts }); }} />
        {pinned ? pinnedExtra : null}
      </div>
      {documentName === null || !withStatements ? null : <RegestOpening title={documentName} summary={summary} jumps={jumps} onJump={(target) => { leadTo(`[id=${JSON.stringify(target)}]`); }} />}
      {/* An invalid or unreadable view says so once; the document still reads, generically (DV-5). */}
      {viewUnreadable && withStatements ? <p className="app-notice-warning rounded p-2 text-sm" role="status">{t("sources.document.regest.viewUnreadable")}</p> : null}
      {/* Entity annotation on a text whose data gives no entity's words says so, rather than showing nothing (#256); a
          view without entity groups has no such layer to report. */}
      {withStatements && readability.entityParts.size > 0 && profile !== null && profile.entities.length > 0 && !entityGroupsShown.some((group) => group.cards.some((card) => card.spans.length > 0))
        ? <p className="app-text-muted text-sm" role="status">{t("sources.document.regest.noEntityWords")}</p> : null}
      {withStatements && anchorWarnings ? <AnchorWarning anchors={anchors} labels={statementLabels} onShow={(key) => { show([key]); }} /> : null}
      <MarkedText
        draw={text}
        {...{
        projected: partNames !== undefined,
        names: textNames,
        paths: partPaths,
        heads,
        document,
        // With statements, the entity boxes also show the annotation set (R5, 6 Nov); document-view.md A4 would keep them
        // apart, which waits on the orchestrator.
        showEntityAnnotations: representation === "annotations" || (withStatements && readability.entityParts.size > 0),
        // A text with its cards elsewhere (`entitiesFirst`) has nothing to stay in view for: pinned, its scroll area
        // would cut off what opens in it, such as a reader's comment box. The control row and a host's band still pin.
        pinned: pinned && !entitiesFirst,
        evidence: marks.length === 0 || !withStatements ? null : { marks, ...focus },
        asides: withStatements ? (entitiesFirst ? undefined : asides)
          : after === undefined ? undefined : new Map([[document.segments[0]?.segmentPath ?? "", after]]),
        }}
      />
      {entitiesFirst ? sections("entities") : null}
      <StatementsSection parts={statementParts} nameOf={(key) => textNames.get(placement.sourcePaths.get(key) ?? key)} statementsOf={(key) => statementsOf(key, partLines.get(key) ?? [])} />
      {unplacedLines.length === 0 || !withStatements ? null : (
        <section className="space-y-1 py-3">
          <h4 className="app-label text-xs">{t("sources.document.regest.unplaced")}</h4>
          {statementsOf("unplaced", unplacedLines, unplacedExtra)}
        </section>
      )}
      {sections(entitiesFirst ? "conclusions" : undefined)}
      </DetailLevelContext.Provider>
    </div>
    </RegestActionsContext.Provider>
  );
}

export default memo(TextWithStatements);

const NO_INDIVIDUALS: ReadonlyMap<string, Individual> = new Map();

/** `items` in groups by `keyOf`, each in its order, the groups in the order they first appear. */
function grouped<T>(items: readonly T[], keyOf: (item: T) => string): T[][] {
  const groups = new Map<string, T[]>();
  for (const item of items) groups.set(keyOf(item), [...(groups.get(keyOf(item)) ?? []), item]);
  return [...groups.values()];
}

const NO_ACTIONS: RegestActions = { nameSegment: (segmentPath) => segmentPath };

/** The page's marked text, drawn as a part of its own so the view hands it its props, never calls it while rendering. */
function MarkedText({ draw, ...props }: MarkedTextProps & { readonly draw: (props: MarkedTextProps) => ReactNode }) {
  return draw(props);
}
