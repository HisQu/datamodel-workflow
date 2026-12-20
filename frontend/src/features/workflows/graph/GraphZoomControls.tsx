import { ArrowsPointingInIcon, MinusIcon, PlusIcon } from "@heroicons/react/20/solid";
import { useReactFlow } from "@xyflow/react";
import { useTranslation } from "react-i18next";
import IconButton from "../../../ui/buttons/IconButton";

/**
 * Zoom in, zoom out and fit, in a strip beside the canvas rather than over it, so they
 * never cover a node. Fitting goes back to the opening view: the whole graph where it
 * reads, its start where it does not.
 */
export default function GraphZoomControls({ onFit }: { onFit: () => void }) {
  const { t } = useTranslation();
  const { zoomIn, zoomOut } = useReactFlow();
  const buttonClass = "app-flow-control";
  return (
    <div className="app-flow-controls flex flex-col" role="group" aria-label={t("workflows.graph.controls")}>
      <IconButton
        label={t("workflows.graph.zoomIn")}
        className={buttonClass}
        onClick={() => void zoomIn({ duration: 150 })}
      >
        <PlusIcon className="size-4" aria-hidden="true" />
      </IconButton>
      <IconButton
        label={t("workflows.graph.zoomOut")}
        className={buttonClass}
        onClick={() => void zoomOut({ duration: 150 })}
      >
        <MinusIcon className="size-4" aria-hidden="true" />
      </IconButton>
      <IconButton label={t("workflows.graph.fitView")} className={buttonClass} onClick={onFit}>
        <ArrowsPointingInIcon className="size-4" aria-hidden="true" />
      </IconButton>
    </div>
  );
}
