import type { RefObject } from "react";
import { useTranslation } from "react-i18next";
import { SIDE_PANE_FRAME_NAME } from "./frameBridge";
import type { SidePaneFrame as Frame } from "./splitState";

interface SidePaneFrameProps {
  frame: Frame | null;
  frameRef: RefObject<HTMLIFrameElement | null>;
}

/** The split view's second pane: this app in a frame of the same origin, without a top bar (web-app.md WA-10). */
export default function SidePaneFrame({ frame, frameRef }: SidePaneFrameProps) {
  const { t } = useTranslation();
  if (frame === null) {
    return null;
  }
  return (
    <iframe
      key={frame.key}
      ref={frameRef}
      name={SIDE_PANE_FRAME_NAME}
      src={frame.source}
      title={t("shell.split.frameTitle")}
      className="app-side-page block h-full w-full border-0"
    />
  );
}
