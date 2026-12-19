import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import ConclusionsSection from "./conclusions/ConclusionsSection";
import type { Conclusion } from "./conclusions/regestConclusions";
import EntityCards, { type EntityExtra } from "./entities/EntityCards";
import type { EntityGroup } from "./entities/regestEntities";
import type { StatementExtra } from "./PartStatements";
import type { PlacedStatement } from "./regestParts";
import type { StatementLinking } from "./StatementLinks";
import { type EvidenceFocus, type TermCards, termName } from "../host";
import { type StatementReferences, type ValueReadings } from "../statements/StatementSummary";
import { type AboxViewProfile, classesAbove, type EntityGroupShape, type ShownStatement, type StatementDescription } from "../statements/statementModel";

export interface RegestSectionsProps {
  /** The lines beside the parts and in the unplaced list, conclusions taken out. */
  readonly lines: readonly ShownStatement<PlacedStatement>[];
  /** `conclusionsOf(all lines, profile.conclusions)`, numbered after `lines`. */
  readonly conclusions: readonly Conclusion[];
  /** "#n kinds" by statement key, as the bars carry it. */
  readonly labels: ReadonlyMap<string, string>;
  readonly numbers: ReadonlyMap<string, number>;
  readonly focus: EvidenceFocus;
  readonly profile: AboxViewProfile;
  readonly cards: ReadonlyMap<string, TermCards | null>;
  /** The document's entity groups (`documentEntities`), the same its entity marks follow. */
  readonly groups: readonly EntityGroup<EntityGroupShape>[];
  readonly extra: StatementExtra | undefined;
  /** How dates and amounts read, the same as beside the text (`TextWithStatements`' memo). */
  readonly readings: ValueReadings | undefined;
  /** The regest's statements by what each is about, the same as beside the text, so a conclusion names them too. */
  readonly references?: StatementReferences;
  readonly partNames?: ReadonlyMap<string, string>;
  /** How a card names other statements (`StatementLinks`), as beside the text. */
  readonly links?: StatementLinking;
  readonly entityExtra?: EntityExtra | undefined;
  /** One of the two sections alone, as a host places them; without, both. */
  readonly only?: "conclusions" | "entities" | undefined;
}

/**
 * What Daniel's regest viewer shows after a vita's texts, in his order: the conclusions, then the
 * persons, places and benefices (`render_vita`). Both follow the project's view profile (C-B7 AB-5)
 * and the regest's focus, so a card or a premise leads to the words and line it stands for.
 */
export default function RegestSections({ lines, conclusions, labels, numbers, focus, profile, cards, groups, extra, readings, references, partNames, links, entityExtra, only }: RegestSectionsProps) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? "en";
  const shown = useMemo(() => [...lines, ...conclusions.map((conclusion) => conclusion.line)], [lines, conclusions]);
  const lineOf = new Map(shown.map((line) => [line.shown.key, line]));
  // A line without a number, such as a relation, by what it says: the label of its first property.
  const labelOf = (key: string) => {
    const label = labels.get(key);
    if (label !== undefined) return label;
    const line = lineOf.get(key);
    const property = line?.layout.said.flatMap((description) => description.rows)[0]?.property;
    return line === undefined || property === undefined ? t("sources.document.regest.unnamed") : termName(property, cards.get(line.shown.modelCommit) ?? null, language);
  };
  const commit = shown[0]?.shown.modelCommit ?? null;
  // What the data says of each individual, its fullest description in any line: an entity card's "mehr".
  const descriptions = useMemo(() => {
    const fullest = new Map<string, StatementDescription>();
    for (const line of lines) for (const description of [...line.layout.said, ...line.layout.evidence]) {
      if (description.rows.length > (fullest.get(description.individual.iri)?.rows.length ?? 0)) fullest.set(description.individual.iri, description);
    }
    return fullest;
  }, [lines]);
  return (
    <>
      {profile.conclusions === null || only === "entities" ? null : (
        <ConclusionsSection
          conclusions={conclusions}
          shape={profile.conclusions}
          labelOf={labelOf}
          numbers={numbers}
          cards={cards}
          focus={focus}
          extra={extra}
          statementShape={profile.statements}
          readings={readings}
          references={references}
          links={links}
        />
      )}
      {only === "conclusions" ? null : <EntityCards extra={entityExtra} groups={groups} labelOf={labelOf} links={links} mentionClass={profile.mentions?.[0]} classesAbove={(classes) => classesAbove(classes, (iri) => [...cards.values()].find((terms) => terms?.has(iri) === true)?.get(iri)?.parents ?? [])} focus={focus} terms={{ commit, cards: commit === null ? null : cards.get(commit) ?? null }} partNames={partNames} describe={(iri) => descriptions.get(iri)} />}
    </>
  );
}
