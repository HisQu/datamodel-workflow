import { useId } from "react";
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
 * label's description with its guidelines beneath, where the list gives its worked case (the orchestrator, 15 Dec:
 * a reader-facing example is guidance, translated as the rest); the name stays small beside it. One compact option a
 * row, so a whole list, its comment and saving fit in view (the orchestrator, 15 Dec).
 */
export default function LabelChoice({ legend, labels, keys, chosen, onChoose }: LabelChoiceProps) {
  const name = useId();
  return (
    <FieldGroup legend={legend}>
      {/* A long list scrolls in itself, ending in a fade, so the comment and saving under it stay in view (`showCard`
          sizes it to the room left; the orchestrator, 15 Dec). */}
      <div className="app-choice-list grid max-h-[max(12rem,calc(67vh-21rem))] gap-0.5 overflow-y-auto">
        {keys.map((key) => {
          const guidelines = labels?.guidelines.get(key);
          return (
            <ChoiceCard
              key={key}
              name={name}
              checked={chosen === key}
              onChoose={() => {
                onChoose(key);
              }}
              compact={true}
              title={labelMeaning(labels, key)}
              description={guidelines}
              aside={<span className="app-text-muted text-xs">{labels?.labels.get(key) ?? key}</span>}
            />
          );
        })}
      </div>
    </FieldGroup>
  );
}
