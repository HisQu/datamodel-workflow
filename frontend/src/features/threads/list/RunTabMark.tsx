import SpinnerIcon from "../../../ui/feedback/SpinnerIcon";
import { classNames } from "../../../ui/styles/classNames";
import type { RunStateLabel } from "../status/runStateLabels";

/**
 * A Run's state on its tab: a spinner while it works, else a dot in the label's tone; the tab's name and hint say it.
 * Without its word a dot would read as waiting for the person, so a turn about to start spins too, as Working.
 * The ring keeps the dot visible on the strip's band as on the tab that shows, in every theme.
 */
export default function RunTabMark({ label }: { label: RunStateLabel }) {
  if (label.word === "working") return <SpinnerIcon className="h-3.5 w-3.5 shrink-0" />;
  return (
    <span
      aria-hidden="true"
      className={classNames(
        "h-2 w-2 shrink-0 rounded-full ring-2",
        label.tone === "danger"
          ? "bg-[var(--app-danger)] ring-[var(--app-danger-soft)]"
          : "bg-[var(--app-info)] ring-[var(--app-info-soft)]",
      )}
    />
  );
}
