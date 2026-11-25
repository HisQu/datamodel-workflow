import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { EvidenceFocus } from "../../../../annotation";
import type { StatementCardShape, StatementReferences, ValueReadings } from "../../../../knowledgeData";
import type { TermCards } from "../../../../ontology";
import PartStatements from "../PartStatements";
import type { PlacedStatement } from "../regestParts";
import type { StatementLinking } from "../StatementLinks";
import { withoutPremiseRows, type Conclusion, type ConclusionShape } from "./regestConclusions";

interface ConclusionsSectionProps {
  readonly conclusions: readonly Conclusion[];
  readonly shape: ConclusionShape;
  /** "#n kinds" by statement key, as the statements' words carry it in the text. */
  readonly labelOf: (statementKey: string) => string;
  readonly numbers: ReadonlyMap<string, number>;
  readonly cards: ReadonlyMap<string, TermCards | null>;
  readonly focus: EvidenceFocus;
  readonly askInProject: string | undefined;
  readonly extra: ((statement: PlacedStatement) => ReactNode) | undefined;
  /** How the project's profile reads one statement (Daniel's card). */
  readonly statementShape: StatementCardShape | null;
  /** How dates and amounts read, the same as beside the text. */
  readonly readings: ValueReadings | undefined;
  /** The regest's statements by what each is about, so a conclusion's value naming one reads as it. */
  readonly references?: StatementReferences;
  /** How a conclusion's card names other statements, as beside the text. */
  readonly links?: StatementLinking;
}

/**
 * The statements concluded from others (Daniel's "Schlussfolgerungen", *erschlossen*), after the text:
 * each read as any statement is, with the statements it rests on, which follow into the text. None,
 * no section, as in his viewer.
 */
export default function ConclusionsSection({ conclusions, shape, labelOf, numbers, cards, focus, askInProject, extra, statementShape, readings, references, links }: ConclusionsSectionProps) {
  const { t } = useTranslation();
  if (conclusions.length === 0) return null;
  const premisesOf = new Map(conclusions.map((conclusion) => [conclusion.line.shown.key, conclusion.premises]));
  // Its premises are a link row like any other ("Beruht auf #1 Provision"), after the card's own.
  const basedOn: StatementLinking = {
    rows: (key) => [{ label: t("sources.document.conclusions.basedOn"), lead: "", targets: premisesOf.get(key) ?? [] }, ...(links?.rows(key) ?? [])],
    labelOf: links?.labelOf ?? labelOf,
    colourOf: links?.colourOf ?? (() => undefined),
    ...(links?.refOf === undefined ? {} : { refOf: links.refOf }),
  };
  return (
    <section id="regest-conclusions" aria-labelledby="regest-conclusions-title" className="space-y-1 py-3">
      <h3 id="regest-conclusions-title" className="app-title text-base font-semibold">{t("sources.document.conclusions.title")}</h3>
      <PartStatements
        items={conclusions.map((conclusion) => withoutPremiseRows(conclusion.line, shape))}
        cards={cards}
        focus={focus}
        askInProject={askInProject}
        extra={extra}
        links={basedOn}
        inferred
        numbers={numbers}
        shape={statementShape}
        readings={readings}
        references={references}
      />
    </section>
  );
}
