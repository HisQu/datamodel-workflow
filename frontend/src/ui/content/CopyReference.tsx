import { CheckIcon, ClipboardDocumentIcon } from "@heroicons/react/24/outline";
import { useId, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import IconButton from "../buttons/IconButton";
import { classNames } from "../styles/classNames";
import { useCopyToClipboard } from "./useCopyToClipboard";

interface CopyReferenceProps {
  /** The exact ID, hash or reference: copied on click and shown in the tooltip. */
  value: string;
  /** The accessible name, saying what is copied. "Copy reference" by default. */
  label?: string;
  className?: string;
}

const TOOLTIP_GAP_PX = 4;

/** Below the button, growing away from the nearer window edge. */
function tooltipPosition(anchor: DOMRect): CSSProperties {
  const top = anchor.bottom + TOOLTIP_GAP_PX;
  return anchor.left < window.innerWidth / 2
    ? { top, left: anchor.left }
    : { top, right: window.innerWidth - anchor.right };
}

/**
 * A small icon button in place of a visible ID or hash: readers see the name next to it,
 * and whoever cites copies the exact reference from here. The tooltip lives in a portal,
 * so sidebars and scrolling panes don't clip it.
 */
export default function CopyReference({ value, label, className }: CopyReferenceProps) {
  const { t } = useTranslation();
  const { status, copy } = useCopyToClipboard();
  const descriptionId = useId();
  const [anchor, setAnchor] = useState<DOMRect | null>(null);
  const outcome = status === "idle" ? "" : t(`common.copyReference.${status}`);
  const show = (event: { currentTarget: HTMLElement }) => { setAnchor(event.currentTarget.getBoundingClientRect()); };
  const hide = () => { setAnchor(null); };
  return (
    <span className={classNames("inline-flex shrink-0", className)}>
      <IconButton
        label={label ?? t("common.copyReference.label")}
        aria-describedby={descriptionId}
        onClick={() => { copy(value); }}
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={hide}
        className="h-6 w-6 p-1"
      >
        {status === "copied" ? <CheckIcon className="h-3.5 w-3.5" /> : <ClipboardDocumentIcon className="h-3.5 w-3.5" />}
      </IconButton>
      <span id={descriptionId} className="sr-only">{value}</span>
      <span className="sr-only" aria-live="polite">{outcome}</span>
      {anchor === null
        ? null
        : createPortal(
          <span aria-hidden="true" className="app-tooltip app-copy-reference-tooltip font-mono" style={tooltipPosition(anchor)}>
            {outcome === "" ? value : outcome}
          </span>,
          document.body,
        )}
    </span>
  );
}
