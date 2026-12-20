import { useId, type ComponentType, type SVGProps } from "react";
import TopbarControl from "../buttons/TopbarControl";
import AnchoredTooltip from "../overlays/AnchoredTooltip";
import { useAnchoredTooltip } from "../overlays/useAnchoredTooltip";
import { classNames } from "../styles/classNames";

export type TopbarStatusTone = "checking" | "connected" | "degraded" | "offline";

const GLYPH_CLASS: Record<TopbarStatusTone, string> = {
  checking: "",
  connected: "app-connection-glyph-connected",
  degraded: "app-connection-glyph-degraded",
  offline: "app-connection-glyph-offline",
};

interface TopbarStatusProps {
  /** What it is about (the server, the PC), so two statuses side by side tell themselves apart. */
  readonly icon: ComponentType<SVGProps<SVGSVGElement>>;
  readonly tone: TopbarStatusTone;
  readonly label: string;
  readonly explanation: string;
  readonly ariaLabel: string;
  /** A click checks again, or opens the page that holds the details. */
  readonly action: { readonly onClick: () => void } | { readonly to: string };
}

/**
 * A status glyph in the top bar (the server's readiness, the connector's presence): its label
 * from a wide screen on, its explanation on hover or focus and for screen readers (P-C).
 */
export default function TopbarStatus({ icon: Icon, tone, label, explanation, ariaLabel, action }: TopbarStatusProps) {
  const tooltip = useAnchoredTooltip();
  const explanationId = useId();
  const content = (
    <>
      <Icon className={classNames("app-connection-glyph", GLYPH_CLASS[tone])} aria-hidden="true" />
      <span className="hidden 2xl:inline">{label}</span>
    </>
  );
  const shared = {
    "aria-label": ariaLabel,
    "aria-describedby": explanationId,
    ...tooltip.hoverProps(),
    ...tooltip.focusProps(),
  };
  return (
    <>
      {"to" in action ? (
        <TopbarControl as="link" to={action.to} {...shared}>
          {content}
        </TopbarControl>
      ) : (
        <TopbarControl onClick={action.onClick} {...shared}>
          {content}
        </TopbarControl>
      )}
      <span id={explanationId} className="sr-only">
        {explanation}
      </span>
      {tooltip.shown === null ? null : (
        <AnchoredTooltip anchor={tooltip.shown.anchor} className="w-64">
          <span className="block font-medium">{label}</span>
          <span className="block">{explanation}</span>
        </AnchoredTooltip>
      )}
    </>
  );
}
