import { type CSSProperties, Fragment, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { StatementChip, type StatementLinking } from "../StatementLinks";
import TextFocusButton from "../TextFocusButton";
import { entityKey, type EntityCard, type EntityGroup, type EntityMention } from "./regestEntities";
import { useRegestActions } from "../../actions";
import TermLink, { KindLink } from "../../TermLink";
import { classNames, type EvidenceFocus, orderedLabels, type TermCards, termName } from "../../host";
import { DescriptionRows } from "../../statements/StatementSummary";
import { type EntityGroupShape, type NestedDescription } from "../../statements/statementModel";
import { useCardMore } from "../../statements/useCardMore";

interface EntityCardsProps {
  readonly groups: readonly EntityGroup<EntityGroupShape>[];
  /** "#n kinds" by statement key, as the statements' words carry it in the text. */
  readonly labelOf: (statementKey: string) => string;
  /** How a numbered statement is named ("#3 ‹Pfründenbesitz›"); a line without a number reads as plain words. */
  readonly links?: StatementLinking | undefined;
  /** The class whose label names an entity's words ("Erwähnung"); without, DMW's own word. */
  readonly mentionClass?: string | undefined;
  /** Every class above one of `classes`, by the data model's parents. */
  readonly classesAbove: (classes: readonly string[]) => ReadonlySet<string>;
  readonly focus: EvidenceFocus;
  /** The terms of the data model version the statements were written against, which name the classes. */
  readonly terms: { readonly commit: string | null; readonly cards: TermCards | null };
  /** Part names for a text read from its graph, whose keys are never shown. */
  readonly partNames?: ReadonlyMap<string, string> | undefined;
  /** What the data says of an entity, which its card's "mehr" opens (Daniel's per-card fold); without, nothing more. */
  readonly describe?: (iri: string) => NestedDescription | undefined;
  readonly extra?: EntityExtra | undefined;
}

/** What a host shows on an entity's card, at its foot, and under each of its mentions (a reading round's verdicts). */
export interface EntityExtra {
  readonly card: (card: EntityCard) => ReactNode;
  readonly mention: (card: EntityCard, mention: EntityMention) => ReactNode;
}

/**
 * Daniel's "Personen, Orte, Pfründen" (`render_entities`), after the text: per group of the project's
 * profile, a card for each entity with its words in the text and the statements about it. Each
 * follows into the text as the statement's own line does. No entities, no section.
 */
export default function EntityCards({ groups, labelOf, links, mentionClass, classesAbove, focus, terms, partNames, describe, extra }: EntityCardsProps) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? "en";
  if (groups.length === 0) return null;
  const titleOf = (shape: EntityGroupShape | null) => {
    if (shape === null) return t("sources.document.entities.other");
    const first = shape.classes[0];
    return orderedLabels(shape.title, language)[0]?.value ?? (first === undefined ? "" : termName(first, terms.cards, language));
  };
  // Groups the view titles alike read as one, each keeping its own kind and colour (Daniel's "Orte": dioceses and places).
  const sections: { title: string; groups: (typeof groups)[number][] }[] = [];
  for (const group of groups) {
    const title = titleOf(group.shape), last = sections.at(-1);
    if (last?.title === title) last.groups.push(group);
    else sections.push({ title, groups: [group] });
  }
  return (
    <section id="regest-entities" aria-labelledby="regest-entities-title" className="space-y-3 py-3">
      <h3 id="regest-entities-title" className="app-title text-base font-semibold">{sections.map((section) => section.title).join(", ")}</h3>
      {sections.map((section) => (
        <div key={section.title} className="space-y-1">
          <h4 className="app-label text-xs uppercase tracking-wide">{section.title}</h4>
          <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,26rem),1fr))] items-start gap-2">
            {section.groups.flatMap((group) => group.cards.map((card) => <EntityCardView key={card.individual.iri} card={card} shape={group.shape} labelOf={labelOf} links={links} mentionClass={mentionClass} classesAbove={classesAbove} focus={focus} terms={terms} partNames={partNames} describe={describe} extra={extra} />))}
          </ul>
        </div>
      ))}
    </section>
  );
}

function EntityCardView({ card, shape, labelOf, links, mentionClass, classesAbove, focus, terms, partNames, describe, extra }: { card: EntityCard; shape: EntityGroupShape | null } & Omit<EntityCardsProps, "groups">) {
  const { t } = useTranslation();
  const segmentDisplayName = useRegestActions().nameSegment;
  const description = describe?.(card.individual.iri);
  const { level, button } = useCardMore(description !== undefined && description.rows.length > 0);
  // Its kind is the class its group gathers it by, as its marks name it (Daniel's `entity_kind`: "Pfründe", "Diözese").
  const all = [...card.individual.classes, ...classesAbove(card.individual.classes)];
  const kind = shape?.classes.find((iri) => all.includes(iri));
  const colour = shape?.colour ?? undefined;
  // Chosen, it stays marked as chosen while the pointer previews something else: a jump shows where it landed (#266).
  return (
    <li data-entity={card.individual.iri} className={classNames("app-statement-card space-y-1", focus.selected.has(entityKey(card.individual.iri)) && "app-evidence-focused")} style={colour === undefined ? undefined : ({ "--mark-color": colour } as CSSProperties)}>
      <p className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-1">
        <span className="app-title font-semibold">{card.name ?? t("sources.document.regest.unnamed")}</span>
        {kind === undefined ? null : <span className="app-mark-chip"><KindLink iri={kind} commit={terms.commit} cards={terms.cards} /></span>}
        {button}
      </p>
      <dl className="grid grid-cols-[fit-content(50%)_minmax(0,1fr)] gap-x-3 gap-y-1">
        {card.mentions.length === 0 ? null : (
          <div className="contents">
            <dt className="app-text-muted app-row-key">{mentionClass === undefined ? t("sources.document.entities.mentions") : <TermLink iri={mentionClass} commit={terms.commit} cards={terms.cards} />}</dt>
            <dd className="flex min-w-0 flex-wrap gap-x-3 gap-y-0.5">
              {/* Each mention is the text's evidence for the entity, its words shown even where they spell its name (Daniel's). */}
              {card.mentions.map((mention) => {
                const where = mention.segmentPath === null ? null : partNames === undefined ? segmentDisplayName(mention.segmentPath) : partNames.get(mention.segmentPath) ?? null;
                return (
                  <Fragment key={mention.key}>
                    <TextFocusButton statementKey={mention.key} focus={focus} className="rounded px-0.5">
                      <q>{mention.words}</q>
                      {where === null ? null : <> <span className="app-link inline-block max-w-full text-xs underline underline-offset-2">{where}</span></>}
                    </TextFocusButton>
                    {extra?.mention(card, mention)}
                  </Fragment>
                );
              })}
            </dd>
          </div>
        )}
        {card.statements.length === 0 ? null : (
          <div className="contents">
            <dt className="app-text-muted app-row-key">{t("sources.document.added.statements")}</dt>
            <dd className="flex min-w-0 flex-wrap gap-1">
              {/* Only numbered statements are chips, as on the text; a relation reads as its words (usability round 5). */}
              {card.statements.map((key) => (links?.refOf?.(key) === undefined
                ? <TextFocusButton key={key} statementKey={key} focus={focus} className="app-text-muted rounded px-0.5 text-xs">{labelOf(key)}</TextFocusButton>
                : <StatementChip key={key} statementKey={key} links={links} focus={focus} />))}
            </dd>
          </div>
        )}
      </dl>
      {description === undefined || level === "essentials" ? null : <DescriptionRows description={description} cards={terms.cards} commit={terms.commit ?? ""} />}
      {extra?.card(card)}
    </li>
  );
}
