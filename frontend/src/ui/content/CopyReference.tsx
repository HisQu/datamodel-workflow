import { CheckIcon, ClipboardDocumentIcon } from "@heroicons/react/24/outline";
import { useId } from "react";
import { useTranslation } from "react-i18next";
import IconButton from "../buttons/IconButton";
import HoverTooltip from "../overlays/HoverTooltip";
import { useCopyToClipboard } from "./useCopyToClipboard";

interface CopyReferenceProps {
  /** The exact ID, hash or reference: copied on click and shown in the tooltip. */
  value: string;
  /** The accessible name, saying what is copied. "Copy reference" by default. */
  label?: string;
  className?: string;
}

/**
 * A small icon button in place of a visible ID or hash: readers see the name next to it,
 * and whoever cites copies the exact reference from here.
 */
export default function CopyReference({ value, label, className }: CopyReferenceProps) {
  const { t } = useTranslation();
  const { status, copy } = useCopyToClipboard();
  const tooltipId = useId();
  const outcome = status === "idle" ? "" : t(`common.copyReference.${status}`);
  return (
    <HoverTooltip
      id={tooltipId}
      placement="below"
      className={className}
      tooltipClassName="app-copy-reference-tooltip font-mono"
      tooltip={outcome === "" ? value : outcome}
    >
      <IconButton
        label={label ?? t("common.copyReference.label")}
        aria-describedby={tooltipId}
        onClick={() => { copy(value); }}
        className="h-6 w-6 p-1"
      >
        {status === "copied" ? <CheckIcon className="h-3.5 w-3.5" /> : <ClipboardDocumentIcon className="h-3.5 w-3.5" />}
      </IconButton>
      <span className="sr-only" aria-live="polite">{outcome}</span>
    </HoverTooltip>
  );
}
