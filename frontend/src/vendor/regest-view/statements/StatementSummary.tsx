import { createContext, Fragment, useContext, type CSSProperties, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { DetailLevelContext, foldAt } from "./detailLevel";
import { useCardMore } from "./useCardMore";
import { statementCard, statementStatus, type StatementCard } from "./statementCard";
import { readAmount, readDate, type AmountReadingShape, type DateReadingShape } from "./valueReadings";
import StatementRow from "./StatementRow";
import TermLink from "../TermLink";
import { classNames, orderedLabels, type TermCards, termName } from "../host";
import { Chip } from "../parts";
import { classesAbove, type Individual, mostSpecificClasses, type NestedDescription, type NestedValue, nestSaid, type ParticipationShape, type RoleWordShape, type StatementCardShape, type StatementLayout, type StatementValue } from "./statementModel";

interface StatementSummaryProps {
  /** The statement as its view lays it out (`layOutStatement`). */
  readonly layout: StatementLayout;
  /** What the agent wrote about it; `""` for nothing. */
  readonly note: string;
  /** The commit of the data model version it was written against, where its terms open. */
  readonly modelCommit: string;
  /** The terms of that version in the statement's own project, which name them; `null` names them by their IRIs' ends. */
  readonly cards: TermCards | null;
  /** Its number in reading order, which its words in the text also carry; `null` for none. */
  readonly number: number | null;
  /** How the project's profile reads one statement (Daniel's card); `null` shows it as written. */
  readonly shape: StatementCardShape | null;
  /** How its dates and amounts read as one value (the profile's `dates` and `amounts`); without, as written. */
  readonly readings?: ValueReadings;
  /** The other statements shown beside it, by what each is about; without, a value names only itself. */
  readonly references?: StatementReferences;
  /** Its kind's colour, the same as its mark's (the view's family); without, the shared chip. */
  readonly colour?: string | undefined;
  /** Concluded from others: its kind's chip outlined, dashed (Daniel's *erschlossen*), not filled. */
  readonly inferred?: boolean;
  /** Its number as the control that leads to its words, pressed while they stay highlighted; without, plain. */
  readonly numberAction?: { readonly pressed: boolean; readonly label: string; readonly onActivate: () => void; readonly onFocus: () => void; readonly onBlur: () => void };
  /** The other texts that name a participant this statement's own text doesn't, by the participant's IRI. */
  readonly namedIn?: (actor: string) => readonly string[];
  /** Its own words, under its card's head (Daniel's quote). */
  readonly quote?: ReactNode;
  /** What the host shows under one node of its evidence (a mention, an attestation), by the node's IRI. */
  readonly evidenceExtra?: ((node: string) => ReactNode) | undefined;
  /** The host opens this card's evidence as the technical level does: a reader reports on its marked words. */
  readonly evidenceOpen?: boolean | undefined;
}

/**
 * The statements shown together, by the IRI of what each is about (its card's event or state, `<iri>` as `Individual`
 * writes it): a value naming one reads as that statement's "#n kind" and chooses it, as Daniel's viewer refers to a
 * statement by its number.
 */
export interface StatementReferences {
  readonly labelOf: ReadonlyMap<string, string>;
  readonly onChoose: (about: string) => void;
  /** The kind of an entity the page has a card for ("Pfründe"), by its IRI; absent for one it has none for. */
  readonly entityKind?: (iri: string) => string | undefined;
  /** Leads to an entity's card, by its IRI; with `entityKind`, its name reads as a link. */
  readonly onEntity?: (iri: string) => void;
  /** Leads to a part of the text by the name a card gives it ("genannt in: …"). */
  readonly onPart?: (name: string) => void;
}

const NO_REFERENCES: StatementReferences = { labelOf: new Map(), onChoose: () => undefined };
const ReferencesContext = createContext<StatementReferences>(NO_REFERENCES);

/** The profile's readings of dates and amounts, for every value of one statement. */
export interface ValueReadings {
  readonly dates: DateReadingShape | null;
  readonly amounts: AmountReadingShape | null;
}

const NO_READINGS: ValueReadings = { dates: null, amounts: null };
const ReadingsContext = createContext<ValueReadings>(NO_READINGS);

/**
 * One statement as a historian reads it (F94, O-1): the class of what it is about and its name,
 * then one row per property under the data model's label. Its words are the text's, quoted only
 * where its card is given them (`quote`); a term opens on the Data model beside (F75). The evidence that anchors it in
 * the text, such as its mentions and attestations, follows closed (AB-5), with the note when the
 * statement itself only names things.
 */
export default function StatementSummary({ readings = NO_READINGS, references = NO_REFERENCES, ...props }: StatementSummaryProps) {
  return (
    <ReadingsContext.Provider value={readings}>
      <ReferencesContext.Provider value={references}><Summary {...props} /></ReferencesContext.Provider>
    </ReadingsContext.Provider>
  );
}

function Summary({ layout: served, note, modelCommit, cards, number, shape, colour, inferred = false, namedIn, numberAction, quote, evidenceExtra, evidenceOpen = false }: Omit<StatementSummaryProps, "readings" | "references">) {
  const { t } = useTranslation();
  // Its status heads its card, and so is not repeated among its rows.
  const { status, layout } = statementStatus(served, shape);
  // What it says, as one whole: each part under the value that names it (`nestSaid`).
  // Its card is the first part that reads as one, as the reader numbers it; the rest follows from Details on.
  const roots = nestSaid(layout.said);
  const main = roots.find((root) => statementCard(root, shape) !== null) ?? roots[0];
  const others = roots.filter((root) => root !== main);
  const card = statementCard(main, shape);
  const numbered = number === null ? null : numberAction === undefined ? <b className="app-title tabular-nums">#{number}</b> : (
    <button type="button" className="app-title rounded font-bold tabular-nums" aria-pressed={numberAction.pressed} aria-label={`#${String(number)} ${numberAction.label}`} title={numberAction.label}
      onClick={numberAction.onActivate} onFocus={numberAction.onFocus} onBlur={numberAction.onBlur}>#{number}</button>
  );
  const separated = (description: NestedDescription) => (
    <div key={description.individual.iri} className="border-t border-[var(--app-border)] pt-1">
      <Described description={description} cards={cards} commit={modelCommit} />
    </div>
  );
  // Daniel's levels: the essentials show what it says only; details add the evidence, folded, with the agent's note in
  // it; technical opens the fold. The note is the agent's reasoning, not what the data says, so it never stands open
  // beside the claim (usability round 4: "Move it under Evidence (Details) or Technical"); a statement without evidence
  // shows its note at the technical level only.
  // The Essentials show the rows the view names for them; More opens this card to the rest (Daniel's per-card fold), its
  // evidence closed as the details show it (#264). Every fold follows `foldAt`.
  const essentials = shape?.essentials ?? null;
  const rowsHidden = card !== null && essentials !== null && card.rows.some((row) => !essentials.has(row.property));
  const { level: chosen, button: moreButton } = useCardMore(layout.evidence.length > 0 || rowsHidden);
  const level = evidenceOpen ? "technical" : chosen;
  const noteText = note === "" || level === "essentials" ? null : <p className="app-text-muted text-xs">{note}</p>;
  const evidence = <>{layout.evidence.map((description) => <Fragment key={description.individual.iri}>{separated(description)}{evidenceExtra?.(description.individual.iri)}</Fragment>)}{noteText}</>;
  const shown = card === null || essentials === null || !rowsHidden || level !== "essentials" ? card : { ...card, rows: card.rows.filter((row) => essentials.has(row.property)) };
  return (
    <DetailLevelContext.Provider value={level}><div className="space-y-1">
      {shown !== null ? <Card card={shown} number={numbered} cards={cards} commit={modelCommit} participation={shape?.participation ?? null} colour={colour} inferred={inferred} namedIn={namedIn} action={moreButton} quote={quote} status={status} />
        : main === undefined ? numbered : <NestedValue description={main} cards={cards} commit={modelCommit} number={numbered} top />}
      {card !== null && level === "essentials" ? null : others.map(separated)}
      {shown === null ? moreButton : null}
      {layout.evidence.length === 0 ? (level === "technical" ? noteText : null) : (foldAt(level) === "hidden" && main !== undefined) ? null : main === undefined ? (
        // A line that is only evidence sits in its part's one evidence fold (PartStatements): shown as it is, no label.
        <div className="space-y-1 text-xs">{evidence}</div>
      ) : (
        <details className="space-y-1 text-xs" open={foldAt(level) === "open"}>
          <summary className="app-text-muted w-fit cursor-pointer">{t("data.abox.evidence")}</summary>
          {evidence}
        </details>
      )}
    </div></DetailLevelContext.Provider>
  );
}

interface Named {
  readonly cards: TermCards | null;
  readonly commit: string;
}

/**
 * What the text calls it: its label, else the words that say it (Daniel's surface form). Those
 * words are often the whole passage beside it, so they take one line, the rest on hover.
 */
function NameOf({ individual, className }: { individual: Individual; className?: string }) {
  if (individual.name !== null) return <span className={className}>{individual.name}</span>;
  if (individual.words === null) return null;
  return <span className={classNames("inline-block max-w-full truncate align-bottom", className)} title={individual.words}>{individual.words}</span>;
}

/** Its most specific classes, by the data model's parents; all of them until those load. */
function kindsOf(individual: Individual, cards: TermCards | null): string[] {
  return mostSpecificClasses(individual.classes, (iri) => cards?.get(iri)?.parents ?? []);
}

/**
 * Daniel's statement card: its number and kind, the class of what it is about; who takes part in
 * which role, one line each; then the rest it says under the data model's labels.
 */
function Card({ card, number, participation, cards, commit, colour, inferred, namedIn, action, quote, status }: Named & { card: StatementCard; number: ReactNode; participation: ParticipationShape | null; colour: string | undefined; inferred: boolean; namedIn: ((actor: string) => readonly string[]) | undefined; action: ReactNode; quote: ReactNode; status: string | null }) {
  const { t } = useTranslation();
  const level = useContext(DetailLevelContext);
  // Its kind chip carries its mark's colour (contract of 25 Nov); what it is about is named from Details on, the
  // Essentials keeping to the kind and the short rows (Daniel's summary sits at his level 2).
  const kinds = kindsOf(card.about.individual, cards).map((iri) => <TermLink key={iri} iri={iri} commit={commit} cards={cards} />);
  return (
    <>
      <p className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-1">
        {number}
        {colour === undefined ? kinds.map((kind) => <Chip key={kind.key}>{kind}</Chip>) : <span className={inferred ? "app-mark-chip app-mark-chip-inferred" : "app-mark-chip app-mark-chip-filled"} style={{ "--mark-color": colour } as CSSProperties}>{kinds}</span>}
        {card.about.individual.name === null || level === "essentials" ? null : <NameOf individual={card.about.individual} className="app-title font-semibold" />}
        {status === null ? null : <Chip><TermLink iri={status} commit={commit} cards={cards} /></Chip>}
        {action}
      </p>
      {quote}
      <dl className="grid grid-cols-[fit-content(50%)_minmax(0,1fr)] gap-x-3 gap-y-0.5">
        {participation === null || card.participants.length === 0 ? null : (
          // Who takes part, one line each, under the data model's own label (Daniel's "Hat Beteiligung").
          <StatementRow property={<TermLink iri={participation.property} commit={commit} cards={cards} />}>
            {card.participants.map((participant, index) => {
              const actor = participant.actor;
              const iri = actor === null ? null : actor.kind === "individual" ? actor.individual.iri : actor.kind === "nested" ? actor.description.individual.iri : null;
              const elsewhere = iri === null ? [] : namedIn?.(iri) ?? [];
              return (
                <div key={index}>
                  {actor === null ? "?" : <Participant value={actor} cards={cards} commit={commit} />}
                  {elsewhere.length === 0 ? null : <span className="app-text-muted"> (<NamedIn texts={elsewhere} />)</span>}
                  {participant.roles.map((role, roleIndex) => <Role key={roleIndex} role={role} cards={cards} commit={commit} asRole={t("data.abox.asRole")} event={card.about.individual.classes} roleWords={level === "essentials" ? [] : participation.roleWords ?? []} />)}
                </div>
              );
            })}
          </StatementRow>
        )}
        <Rows rows={card.rows} cards={cards} commit={commit} />
      </dl>
    </>
  );
}

/**
 * A participant's role. A role from the data model, such as petitioner, reads "as petitioner"; one the data itself
 * describes, such as a benefice, is named by its class instead, "· benefice: …": "X as <benefice>" misreads as X
 * being the church (Daniel's viewer, `participant`). Where the profile words such a role for the statement's event,
 * it reads "as previous holder of …" (interim `roleWords`, until the data model labels its role terms).
 */
function Role({ role, cards, commit, asRole, event, roleWords }: Named & { role: StatementCard["participants"][number]["roles"][number]; asRole: string; event: readonly string[]; roleWords: readonly RoleWordShape[] }) {
  const { i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? "en";
  const references = useContext(ReferencesContext);
  const individual = role.kind === "individual" ? role.individual : role.kind === "nested" ? role.description.individual : null;
  if (individual === null) return <><span className="app-text-muted"> {asRole} </span><Value value={role} cards={cards} commit={commit} /></>;
  const withParents = (classes: readonly string[]) => new Set([...classes, ...classesAbove(classes, (iri) => cards?.get(iri)?.parents ?? [])]);
  const events = withParents(event);
  const roles = withParents(individual.classes);
  const worded = roleWords.find((each) => events.has(each.event) && roles.has(each.roleClass));
  const words = worded === undefined ? undefined : orderedLabels(worded.words, language)[0]?.value;
  if (words !== undefined) return <><span className="app-text-muted"> {asRole} {words} </span><NameOf individual={individual} /><MentionWords value={role} /></>;
  const kind = kindsOf(individual, cards).map((iri) => termName(iri, cards, language)).join(", ");
  // A role that is an entity with its own card, such as a benefice, is named by its kind on a line of its own under the
  // person (Daniel's "Pfründe: …", S3); a role only named reads "as <its name>".
  // Without the page's entity cards, a role the data types is taken for one.
  const entity = references.entityKind === undefined ? (kind === "" ? undefined : kind) : references.entityKind(individual.iri);
  if (entity !== undefined) return <div><span className="app-text-muted">{entity}: </span><EntityName individual={individual} /><MentionWords value={role} /></div>;
  return <><span className="app-text-muted"> {asRole} </span>{individual.name === null ? kind : <NameOf individual={individual} />}</>;
}

/** What the data says about one individual, row by row under the data model's labels (an entity card's details). */
export function DescriptionRows({ description, cards, commit }: Named & { description: NestedDescription }) {
  return <dl className="grid grid-cols-[fit-content(50%)_minmax(0,1fr)] gap-x-3 gap-y-0.5"><Rows rows={description.rows} cards={cards} commit={commit} /></dl>;
}

function Described({ description, cards, commit, number = null }: Named & { description: NestedDescription; number?: ReactNode }) {
  const { individual, rows } = description;
  // Something described by its properties is named only by a label: its words are the text beside it.
  const named = rows.length === 0 || individual.name !== null;
  return (
    <>
      <p className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-1">
        {number}
        {kindsOf(individual, cards).map((iri) => <Chip key={iri}><TermLink iri={iri} commit={commit} cards={cards} /></Chip>)}
        {named ? <EntityName individual={individual} className="app-title font-semibold" /> : null}
      </p>
      {rows.length === 0 ? null : (
        <dl className="grid grid-cols-[fit-content(50%)_minmax(0,1fr)] gap-x-3 gap-y-0.5">
          <Rows rows={rows} cards={cards} commit={commit} />
        </dl>
      )}
    </>
  );
}

function Rows({ rows, cards, commit }: Named & { rows: NestedDescription["rows"] }) {
  const references = useContext(ReferencesContext);
  // A part described further stands under its value; what another statement is about reads as that statement, never as
  // its whole card a second time (contract of 25 Nov: "nothing appears twice").
  const described = (value: NestedDescription["rows"][number]["values"][number]) => value.kind === "nested"
    && !references.labelOf.has(value.description.individual.iri);
  return rows.map((row) => (
    <StatementRow key={row.property} property={<TermLink iri={row.property} commit={commit} cards={cards} />}>
      {row.values.map((value, index) => (value.kind === "nested" && described(value) ? (
        <NestedValue key={index} description={value.description} cards={cards} commit={commit} />
      ) : <span key={index}>{index === 0 ? null : ", "}<Value value={value} cards={cards} commit={commit} /></span>))}
    </StatementRow>
  ));
}

/**
 * A part this statement describes, under the value that names it. A date or an amount reads as one value by the
 * profile ("Aug 26, 1455 (Julian calendar)", "8 mark of silver"), with the source's words on hover and any row the
 * reading doesn't use beneath it; anything else as written.
 */
function NestedValue({ description, cards, commit, number = null, top = false }: Named & { description: NestedDescription; number?: ReactNode; top?: boolean }) {
  const { i18n } = useTranslation();
  const readings = useContext(ReadingsContext);
  const classes = [...description.individual.classes, ...classesAbove(description.individual.classes, (iri) => cards?.get(iri)?.parents ?? [])];
  const isOf = (shape: readonly string[]) => classes.some((iri) => shape.includes(iri));
  const date = readDate(description, readings.dates, isOf, i18n.resolvedLanguage ?? "en");
  const amount = date === null ? readAmount(description, readings.amounts, isOf) : null;
  // At the technical level a read value also shows all its own rows, the structure under the reading (Sol R10).
  const level = useContext(DetailLevelContext);
  const read = date ?? amount;
  const rest = read === null ? null : level === "technical" ? description.rows : read.rest;
  if (rest === null) {
    // What a statement itself is about stands at its top; a part it describes sits under the value that names it.
    return top ? <Described description={description} cards={cards} commit={commit} number={number} /> : (
      <div className="border-l-2 border-[var(--app-border)] pl-2">
        <Described description={description} cards={cards} commit={commit} />
      </div>
    );
  }
  const reading = (
    <>
      {date === null ? null : (
        <span title={date.original ?? undefined}>
          {date.text}
          {date.calendar === null ? null : <span className="app-text-muted"> (<Value value={date.calendar} cards={cards} commit={commit} />)</span>}
        </span>
      )}
      {amount === null ? null : <span>{amount.value} <Value value={amount.unit} cards={cards} commit={commit} /></span>}
    </>
  );
  return (
    <div>
      {/* A statement that is itself a date or an amount reads as one too, under its number and kind. */}
      {top ? (
        <p className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-1">
          {number}
          {kindsOf(description.individual, cards).map((iri) => <Chip key={iri}><TermLink iri={iri} commit={commit} cards={cards} /></Chip>)}
          {reading}
        </p>
      ) : reading}
      {rest.length === 0 ? null : (
        <dl className="grid grid-cols-[fit-content(50%)_minmax(0,1fr)] gap-x-3 gap-y-0.5 text-xs">
          <Rows rows={rest} cards={cards} commit={commit} />
        </dl>
      )}
    </div>
  );
}

/** A participant as Daniel writes one: the name alone, the kind left to its entity's card; else as any value. */
function Participant({ value, cards, commit }: Named & { value: StatementValue | { readonly kind: "nested"; readonly description: NestedDescription } }) {
  const individual = value.kind === "nested" ? value.description.individual : value.kind === "individual" ? value.individual : null;
  return individual?.name == null ? <Value value={value} cards={cards} commit={commit} /> : <><EntityName individual={individual} /><MentionWords value={value} /></>;
}

/** At the technical level, the words of the mention a value was read through, beside its entity (Daniel's viewer). */
function MentionWords({ value }: { value: StatementValue | NestedValue }) {
  const level = useContext(DetailLevelContext);
  const mention = value.kind === "individual" || value.kind === "nested" ? value.mention : undefined;
  const words = mention?.words ?? mention?.name ?? null;
  return level !== "technical" || words === null ? null : <> <q className="app-text-muted text-xs">{words}</q></>;
}

/** A name with its own card on the page reads as a link, underlined as in Daniel's viewer, to its words; else plain. */
function EntityName({ individual, className }: { individual: Individual; className?: string }) {
  const { entityKind, onEntity } = useContext(ReferencesContext);
  if (onEntity === undefined || entityKind?.(individual.iri) === undefined) return <NameOf individual={individual} className={className} />;
  return <button type="button" className="app-link text-left underline underline-offset-2" onClick={() => { onEntity(individual.iri); }}><NameOf individual={individual} className={className} /></button>;
}

/** "genannt in: …", each part named a link to it where the page can lead there. */
function NamedIn({ texts }: { texts: readonly string[] }) {
  const { t } = useTranslation();
  const { onPart } = useContext(ReferencesContext);
  const [before = "", after = ""] = t("data.abox.namedIn", { texts: "\u0001" }).split("\u0001");
  return <>{before}{texts.map((text, index) => <Fragment key={text}>{index === 0 ? null : ", "}{onPart === undefined ? text : <button type="button" className="app-link underline underline-offset-2" onClick={() => { onPart(text); }}>{text}</button>}</Fragment>)}{after}</>;
}

function Value({ value, cards, commit }: Named & { value: StatementValue | { readonly kind: "nested"; readonly description: NestedDescription } }) {
  const { t, i18n } = useTranslation();
  const references = useContext(ReferencesContext);
  switch (value.kind) {
    case "text":
      return <>{value.text}</>;
    case "term":
      return <TermLink iri={value.iri} commit={commit} cards={cards} />;
    case "individual":
    case "nested": {
      // A participant described in the same statement is named in its line, like any other.
      const individual = value.kind === "nested" ? value.description.individual : value.individual;
      // What another statement shown here is about reads as that statement, "#4 Vacancy", not as the words it was
      // drawn from (usability round 5: "acknowledges" showed clipped fragments and didn't name the statement).
      const reference = references.labelOf.get(individual.iri);
      if (reference !== undefined) {
        return <button type="button" className="app-link font-medium" onClick={() => { references.onChoose(individual.iri); }}>{reference}</button>;
      }
      const kind = kindsOf(individual, cards).map((iri) => termName(iri, cards, i18n.resolvedLanguage ?? "en")).join(", ");
      if (individual.name === null && individual.words === null) return <>{kind === "" ? t("sources.document.regest.unnamed") : kind}</>;
      // An entity with its own card reads as a link to its words in the text (#267).
      return <><EntityName individual={individual} />{kind === "" ? null : <span className="app-text-muted text-xs"> {kind}</span>}<MentionWords value={value} /></>;
    }
  }
}
