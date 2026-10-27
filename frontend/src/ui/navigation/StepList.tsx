import { CheckIcon } from "@heroicons/react/20/solid";
import { classNames } from "../styles/classNames";

export interface StepItem<Key extends string> {
  readonly key: Key;
  readonly label: string;
  readonly complete: boolean;
}

/**
 * The steps of a multi-step dialog, in order, the current one marked. A step before the
 * current one, or a complete one, can be chosen to go back to it.
 */
export default function StepList<Key extends string>({
  label,
  steps,
  current,
  onSelect,
}: {
  label: string;
  steps: readonly StepItem<Key>[];
  current: Key;
  onSelect: (key: Key) => void;
}) {
  const currentIndex = steps.findIndex((step) => step.key === current);
  return (
    <nav aria-label={label}>
      <ol className="flex flex-wrap items-center gap-2 text-sm">
        {steps.map((step, index) => {
          const isCurrent = step.key === current;
          const reachable = !isCurrent && (index < currentIndex || steps.slice(0, index).every((before) => before.complete));
          return (
            <li key={step.key} className="flex items-center gap-2">
              {index > 0 ? <span aria-hidden="true" className="app-text-muted">›</span> : null}
              <button
                type="button"
                className={classNames(
                  "flex items-center gap-1.5 rounded px-2 py-1",
                  isCurrent ? "app-title font-semibold ring-1 ring-[var(--app-accent)]" : "app-text-muted",
                  reachable ? "hover:underline" : "cursor-default",
                )}
                aria-current={isCurrent ? "step" : undefined}
                disabled={!reachable}
                onClick={() => { onSelect(step.key); }}
              >
                <span
                  aria-hidden="true"
                  className={classNames(
                    "flex h-5 w-5 items-center justify-center rounded-full border text-xs",
                    isCurrent ? "border-[var(--app-accent)]" : "",
                  )}
                >
                  {step.complete && !isCurrent ? <CheckIcon className="h-3.5 w-3.5" /> : String(index + 1)}
                </span>
                {step.label}
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
