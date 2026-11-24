import { useId } from "react";
import TopbarControl from "../buttons/TopbarControl";
import AnchoredTooltip from "../overlays/AnchoredTooltip";
import { useAnchoredTooltip } from "../overlays/useAnchoredTooltip";
import { classNames } from "../styles/classNames";

export type TopbarStatusTone = "checking" | "connected" | "degraded" | "offline";

const DOT_CLASS: Record<TopbarStatusTone, string> = {
  checking: "",
  connected: "app-connection-dot-connected",
  degraded: "app-connection-dot-degraded",
  offline: "app-connection-dot-offline",
};

interface TopbarStatusProps {
  readonly tone: TopbarStatusTone;
  readonly label: string;
  readonly explanation: string;
  readonly ariaLabel: string;
  /** A click checks again, or opens the page that holds the details. */
  readonly action: { readonly onClick: () => void } | { readonly to: string };
}

/**
 * A status dot in the top bar (the server's readiness, the connector's presence): its label
 * from a wide screen on, its explanation on hover or focus and for screen readers (P-C).
 */
export default function TopbarStatus({ tone, label, explanation, ariaLabel, action }: TopbarStatusProps) {
  const tooltip = useAnchoredTooltip();
  const explanationId = useId();
  const content = (
    <>
      <span className={classNames("app-connection-dot", DOT_CLASS[tone])} aria-hidden="true" />
      <span className="hidden 2xl:inline">{label}</span>
    </>
  );
  const shared = { "aria-label": ariaLabel, "aria-describedby": explanationId, ...tooltip.hoverProps(), ...tooltip.focusProps() };
  return (
    <>
      {"to" in action
        ? <TopbarControl as="link" to={action.to} {...shared}>{content}</TopbarControl>
        : <TopbarControl onClick={action.onClick} {...shared}>{content}</TopbarControl>}
      <span id={explanationId} className="sr-only">{explanation}</span>
      {tooltip.shown === null ? null : (
        <AnchoredTooltip anchor={tooltip.shown.anchor} className="w-64">
          <span className="block font-medium">{label}</span>
          <span className="block">{explanation}</span>
        </AnchoredTooltip>
      )}
    </>
  );
}
