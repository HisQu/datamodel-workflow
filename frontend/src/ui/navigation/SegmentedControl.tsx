import { useId, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { Decision } from "../../api/access/decisions";
import LockedButton from "../buttons/LockedButton";
import UnavailableButton from "../buttons/UnavailableButton";
import { requirementOf } from "../feedback/requirement";
import AnchoredTooltip from "../overlays/AnchoredTooltip";
import { useAnchoredTooltip } from "../overlays/useAnchoredTooltip";
import { classNames } from "../styles/classNames";
import { switcherOptionClassName, type SwitcherSize } from "../styles/switcherStyles";

export interface SegmentOption<K extends string> {
  readonly key: K;
  readonly label: ReactNode;
  /** A longer explanation, shown on hover or focus in the shared tooltip (IM-RULES); for a disabled option, why. */
  readonly title?: string;
  readonly disabled?: boolean;
  /** The served decision choosing it needs (SOT-02, accounts.md GS-8): refused about where things are, it isn't
   * shown; otherwise it is unavailable and says why instead of `title`, as AppButton's `requires` does. */
  readonly requires?: Decision;
}

interface SegmentedControlProps<K extends string> {
  /** Names the group for screen readers: what is being chosen. */
  label: string;
  options: readonly SegmentOption<K>[];
  /** `null`: none chosen yet. */
  selected: K | null;
  onSelect: (key: K) => void;
  size?: SwitcherSize;
  /** Options share the width, as in a narrow sidebar. */
  fill?: boolean;
  /** A selector for the area around the options, such as their sentences, that a hint's text leaves visible. */
  hintsClearOf?: string;
  className?: string;
}

/**
 * One choice from a few options shown side by side: a filter, a mode or a kind. Each option
 * is a button that says whether it is pressed. For views with their own panel use Tabs.
 */
export default function SegmentedControl<K extends string>({
  label,
  options,
  selected,
  onSelect,
  size = "small",
  fill = false,
  hintsClearOf,
  className,
}: SegmentedControlProps<K>) {
  const { t } = useTranslation();
  // Keyed by option, so a hint shows only while its option still has one: one chosen meanwhile may have lost it.
  const tooltip = useAnchoredTooltip<K>();
  const hintId = useId();
  const shown = options.flatMap((option) => {
    const requirement = option.requires === undefined ? null : requirementOf(t, option.requires);
    if (requirement !== null && !requirement.shown) return [];
    const blocked = requirement?.blocked ?? null;
    // A refused option says its refusal; a disabled one its title, if it has one (P-B): on hover and focus, as every
    // unavailable control does (`UnavailableButton`). One that a permission would open asks for it (`LockedButton`).
    const reason = requirement?.reason ?? (option.disabled === true ? (option.title ?? null) : null);
    return [{ option, blocked, reason, hint: reason === null ? (option.title ?? null) : null }];
  });
  const shownHint = shown.find(({ option }) => option.key === tooltip.shown?.content)?.hint ?? null;
  return (
    <div className={classNames("flex flex-wrap gap-1", className)} role="group" aria-label={label}>
      {shown.map(({ option, blocked, reason, hint }) => {
        const look = classNames(switcherOptionClassName(size, option.key === selected), fill && "flex-1");
        const pressed = option.key === selected;
        if (blocked !== null)
          return (
            <LockedButton
              key={option.key}
              decision={blocked}
              reason={reason ?? ""}
              aria-pressed={pressed}
              // The lock beside the label, as on a button, so the segment keeps its control's height.
              className={classNames(look, "inline-flex items-center gap-1")}
            >
              {option.label}
            </LockedButton>
          );
        if (reason !== null)
          return (
            <UnavailableButton
              key={option.key}
              reason={reason}
              reasonClearOf={hintsClearOf}
              aria-pressed={pressed}
              className={look}
            >
              {option.label}
            </UnavailableButton>
          );
        return (
          <button
            key={option.key}
            type="button"
            aria-pressed={pressed}
            {...(hint === null
              ? {}
              : {
                  "aria-describedby": `${hintId}-${option.key}`,
                  ...tooltip.hoverProps(option.key),
                  ...tooltip.focusProps(option.key),
                })}
            disabled={option.disabled}
            className={look}
            onClick={() => {
              onSelect(option.key);
            }}
          >
            {option.label}
          </button>
        );
      })}
      {/* Each hint as its option's description, outside the button so it doesn't join the option's name. */}
      {shown.map(({ option, hint }) =>
        hint === null ? null : (
          <span key={option.key} id={`${hintId}-${option.key}`} className="sr-only">
            {hint}
          </span>
        ),
      )}
      {shownHint === null || tooltip.shown === null ? null : (
        <AnchoredTooltip
          anchor={tooltip.shown.anchor}
          clearOf={hintsClearOf === undefined ? null : tooltip.shown.anchor.closest(hintsClearOf)}
        >
          {shownHint}
        </AnchoredTooltip>
      )}
    </div>
  );
}
