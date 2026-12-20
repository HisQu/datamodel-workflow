import { useId, type ReactNode } from "react";
import Chip from "../feedback/Chip";
import EmptyState from "../feedback/EmptyState";
import OptionLabel from "./OptionLabel";

/** One thing to pick: its exact value, how it reads, and why it can't be picked, if it can't. */
export interface PickOption {
  readonly key: string;
  readonly text: ReactNode;
  /** One line saying why the server refuses it; `null` for one that may be picked. */
  readonly refusal: string | null;
}

interface PickListProps {
  /** The input's label, naming the group. */
  label: string;
  options: readonly PickOption[];
  /** The picked option's key, or none. */
  value: unknown;
  /** Said while nothing may be picked: none listed, or each refused. */
  empty: string;
  /** Said by a required input while none is picked; `null` for an optional one. */
  choose: string | null;
  onPick: (key: string) => void;
}

/**
 * Picking one recorded thing a step input takes by its exact value, never typed (A8, #230): the
 * options as radio buttons, each by its text; one the server refuses stays listed, disabled, with
 * its reason. With none to pick it says only that.
 */
export default function PickList({ label, options, value, empty, choose, onPick }: PickListProps) {
  const group = useId();
  const pickable = options.some((option) => option.refusal === null);
  const picked = options.some((option) => option.refusal === null && option.key === value);
  return (
    <>
      {options.length === 0 ? null : (
        <ul role="radiogroup" aria-label={label} className="max-h-48 space-y-1 overflow-y-auto">
          {options.map((option) => (
            <li key={option.key}>
              <OptionLabel align="start">
                <input
                  type="radio"
                  name={group}
                  checked={value === option.key}
                  disabled={option.refusal !== null}
                  onChange={() => {
                    onPick(option.key);
                  }}
                />
                <span>
                  {option.text}
                  {option.refusal === null ? null : (
                    <span className="app-text-muted block text-xs">{option.refusal}</span>
                  )}
                </span>
              </OptionLabel>
            </li>
          ))}
        </ul>
      )}
      {!pickable ? (
        <EmptyState size="small">{empty}</EmptyState>
      ) : choose !== null && !picked ? (
        <Chip tone="warning" size="compact">
          {choose}
        </Chip>
      ) : null}
    </>
  );
}
