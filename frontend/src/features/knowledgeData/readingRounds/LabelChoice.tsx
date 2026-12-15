import { useId } from "react";
import { useTranslation } from "react-i18next";
import ChoiceCard from "../../../ui/forms/ChoiceCard";
import FieldGroup from "../../../ui/forms/FieldGroup";
import { labelMeaning, type LabelListNames } from "../../annotation";

interface LabelChoiceProps {
  readonly legend: string;
  /** The round's label list; `null` while it loads or can't be read: labels then show by their keys. */
  readonly labels: LabelListNames | null;
  /** The keys offered, in the list's order. */
  readonly keys: readonly string[];
  readonly chosen: string;
  readonly onChoose: (key: string) => void;
}

/**
 * One label of a round's list, chosen by what it means (the owner, 15 Dec: "the error types names
 * are non important, they just need to know the error and its example"): each option reads as the
 * label's description with its first example beneath; the name stays small beside it.
 */
export default function LabelChoice({ legend, labels, keys, chosen, onChoose }: LabelChoiceProps) {
  const { t } = useTranslation();
  const name = useId();
  return (
    <FieldGroup legend={legend}>
      {/* Bounded, so the statement above stays in view while a long list is open. */}
      <div className="app-source-scroll grid max-h-80 gap-2 p-1 sm:grid-cols-2">
        {keys.map((key) => {
          const example = labels?.examples.get(key);
          return (
            <ChoiceCard key={key} name={name} checked={chosen === key} onChoose={() => { onChoose(key); }}
              title={labelMeaning(labels, key)}
              description={example === undefined ? undefined : t("data.readingRounds.example", { example })}
              aside={<span className="app-text-muted text-xs">{labels?.labels.get(key) ?? key}</span>} />
          );
        })}
      </div>
    </FieldGroup>
  );
}
