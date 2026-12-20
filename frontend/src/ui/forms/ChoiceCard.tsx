import type { ReactNode } from "react";
import { classNames } from "../styles/classNames";

interface ChoiceCardProps {
  /** Radio buttons of one choice share a name. */
  name: string;
  checked: boolean;
  onChoose: () => void;
  title: ReactNode;
  description?: ReactNode;
  /** Something beside the text, such as a copy button for the chosen thing's reference. */
  aside?: ReactNode;
  /** One of a long list read in place: no card around it but the mark of the chosen one, its text in tight lines. */
  compact?: boolean;
}

/**
 * One option of a choice that needs a sentence to explain it, shown as a selectable card.
 * Choosing the chosen option again also tells the host, as a list that closes on a choice
 * needs to close again when the same option is kept.
 */
export default function ChoiceCard({
  name,
  checked,
  onChoose,
  title,
  description,
  aside,
  compact = false,
}: ChoiceCardProps) {
  return (
    <label
      className={classNames(
        compact
          ? "flex cursor-pointer items-baseline gap-2 rounded border border-transparent px-2 py-0.5"
          : "app-choice-card flex cursor-pointer items-start gap-3 p-3",
        checked && "app-choice-card-selected",
      )}
    >
      <input
        type="radio"
        name={name}
        className={classNames("app-choice-input", !compact && "mt-1")}
        checked={checked}
        onChange={onChoose}
        onClick={checked ? onChoose : undefined}
      />
      <span className={classNames("min-w-0", !compact && "space-y-0.5")}>
        <span className="app-choice-title block text-sm">{title}</span>
        {description === undefined || description === "" ? null : (
          <span className="app-choice-description block text-xs">{description}</span>
        )}
      </span>
      {aside === undefined ? null : <span className="ml-auto shrink-0">{aside}</span>}
    </label>
  );
}
