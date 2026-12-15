import { type NestedDescription, type StatementCardShape, type StatementDescription, type StatementLayout } from "./statementModel";

type Row = NestedDescription["rows"][number];
type Value = Row["values"][number];

/** One participant: who, and in which roles, each once; the actor may be missing from the data, and so may every role. */
export interface Participant {
  readonly actor: Value | null;
  readonly roles: readonly Value[];
}

/** The individual a value names, by IRI; `null` for a text or a term. */
function individualOf(value: Value | null): string | null {
  return value?.kind === "individual" ? value.individual.iri : value?.kind === "nested" ? value.description.individual.iri : null;
}

function sameValue(one: Value, other: Value): boolean {
  const iri = individualOf(one);
  if (iri !== null) return iri === individualOf(other);
  return one.kind === "term" ? other.kind === "term" && one.iri === other.iri : one.kind === "text" && other.kind === "text" && one.text === other.text;
}

/**
 * One statement as Daniel's viewer reads it (`regest_viewer.py` render_statement): what it is
 * about, an event or a state, whose class is its kind; who takes part in which role; then the
 * rest of what it says, the event's or state's rows before the statement's own.
 */
export interface StatementCard {
  readonly about: NestedDescription;
  readonly participants: readonly Participant[];
  readonly rows: readonly Row[];
}

/**
 * The card of what a statement says (`nestSaid`'s first root), by the project's profile; `null`
 * when the profile shapes no card or the statement names nothing by its content properties, which
 * then shows as written.
 */
export function statementCard(main: NestedDescription | undefined, shape: StatementCardShape | null): StatementCard | null {
  if (main === undefined || shape === null) return null;
  const contentRow = main.rows.find((row) => shape.content.has(row.property) && row.values.some((value) => value.kind === "nested"));
  const about = contentRow?.values.find((value) => value.kind === "nested");
  if (contentRow === undefined || about?.kind !== "nested") return null;
  const participation = shape.participation;
  // A participation reads as one line only when it says no more than its actor and its role, each once; any other stays
  // a row as written, so the card drops nothing the statement says (Sol R6). What the data says about the actor or the
  // role themselves belongs to their entity's card, not to each statement they take part in (contract of 25 Nov:
  // participants as Daniel writes them, "nothing appears twice").
  const asLine = (value: Value): { actor: Value | null; role: Value | null } | null => {
    if (participation === null || value.kind !== "nested") return null;
    const { rows } = value.description;
    if (!rows.every((inner) => (inner.property === participation.actor || inner.property === participation.role) && inner.values.length === 1)) return null;
    const valueOf = (property: string) => rows.find((inner) => inner.property === property)?.values[0] ?? null;
    return { actor: valueOf(participation.actor), role: valueOf(participation.role) };
  };
  // One actor in several roles is one participant with each role beside it (the owner, 15 Dec: a person listed thrice).
  const participants: { actor: Value | null; roles: Value[] }[] = [];
  const add = ({ actor, role }: { actor: Value | null; role: Value | null }) => {
    const iri = individualOf(actor);
    const same = iri === null ? undefined : participants.find((participant) => individualOf(participant.actor) === iri);
    if (same === undefined) participants.push({ actor, roles: role === null ? [] : [role] });
    else if (role !== null && !same.roles.some((each) => sameValue(each, role))) same.roles.push(role);
  };
  const contentRows = about.description.rows.flatMap((row): Row[] => {
    if (participation === null || row.property !== participation.property) return [row];
    const kept = row.values.filter((value) => {
      const line = asLine(value);
      if (line !== null) add(line);
      return line === null;
    });
    return kept.length === 0 ? [] : [{ property: row.property, values: kept }];
  });
  const restOfContent = contentRow.values.filter((value) => value !== about);
  const ownRows = main.rows.flatMap((row) => (row !== contentRow ? [row] : restOfContent.length === 0 ? [] : [{ property: row.property, values: restOfContent }]));
  // A role the data model names ("as petitioner") reads on the actor's line, so it goes before the roles the data
  // describes, which each take a line of their own ("Pfründe: …").
  const ordered = participants.map(({ actor, roles }) => ({ actor, roles: roles.toSorted((one, other) => Number(individualOf(one) !== null) - Number(individualOf(other) !== null)) }));
  return { about: about.description, participants: ordered, rows: [...contentRows, ...ownRows] };
}

/**
 * A statement's review status, as its card's head shows it (Daniel's status mark; a status a data model derives by rule): the one
 * term the data gives, by the view's `status` property, to what says what the statement is about (the subject of a
 * `content` row); then its layout without that row, so it shows once. `null` and the layout as it is where the view
 * names no status, the data gives none or several, or the view leaves it unmarked (Daniel's: the candidate). The data
 * is read as served: a status derived beside it shows only where D serves it.
 */
export function statementStatus(layout: StatementLayout, shape: StatementCardShape | null): { readonly status: string | null; readonly layout: StatementLayout } {
  const status = shape?.status;
  // Only a statement that reads as a card, whose content it describes (`statementCard`), shows its status at the head.
  const described = new Set(layout.said.map((description) => description.individual.iri));
  const subject = layout.said.find((description) => description.rows.some((row) => shape?.content.has(row.property)
    && row.values.some((value) => value.kind === "individual" && described.has(value.individual.iri))))?.individual.iri;
  if (status === undefined || subject === undefined) return { status: null, layout };
  const isStatus = (description: StatementDescription, row: StatementDescription["rows"][number]) => description.individual.iri === subject && row.property === status.property;
  const values = [...layout.said, ...layout.evidence].flatMap((description) => description.rows.filter((row) => isStatus(description, row)).flatMap((row) => row.values));
  const [value] = values;
  if (values.length !== 1 || value?.kind !== "term" || status.unmarked.has(value.iri)) return { status: null, layout };
  const without = (description: StatementDescription) => ({ ...description, rows: description.rows.filter((row) => !isStatus(description, row)) });
  return {
    status: value.iri,
    // Evidence that said only the status goes with it; what the statement says keeps each description.
    layout: { said: layout.said.map(without), evidence: layout.evidence.map(without).filter((description, index) => description.rows.length > 0 || layout.evidence[index]?.rows.length === 0) },
  };
}
