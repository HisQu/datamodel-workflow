import type { ReactNode } from "react";
import { classNames } from "../styles/classNames";
import { switcherOptionClassName, type SwitcherSize } from "../styles/switcherStyles";

export interface SegmentOption<K extends string> {
  readonly key: K;
  readonly label: ReactNode;
  /** A longer explanation, shown on hover. */
  readonly title?: string;
  readonly disabled?: boolean;
}

interface SegmentedControlProps<K extends string> {
  /** Names the group for screen readers: what is being chosen. */
  label: string;
  options: readonly SegmentOption<K>[];
  selected: K;
  onSelect: (key: K) => void;
  size?: SwitcherSize;
  /** Options share the width, as in a narrow sidebar. */
  fill?: boolean;
  className?: string;
}

/**
 * One choice from a few options shown side by side: a filter, a mode or a kind. Each option
 * is a button that says whether it is pressed. For views with their own panel use Tabs.
 */
export default function SegmentedControl<K extends string>({ label, options, selected, onSelect, size = "small", fill = false, className }: SegmentedControlProps<K>) {
  return (
    <div className={classNames("flex flex-wrap gap-1", className)} role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.key}
          type="button"
          aria-pressed={option.key === selected}
          title={option.title}
          disabled={option.disabled}
          className={classNames(switcherOptionClassName(size, option.key === selected), fill && "flex-1")}
          onClick={() => {
            onSelect(option.key);
          }}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
