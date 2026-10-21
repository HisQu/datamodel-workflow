import type { RefObject } from "react";
import { useTranslation } from "react-i18next";
import { SIDE_PANE_FRAME_NAME } from "./sidePane";
import type { SidePaneFrame as Frame } from "./useSplitView";

interface SidePaneFrameProps {
  frame: Frame | null;
  frameRef: RefObject<HTMLIFrameElement | null>;
}

/** The split view's side page: this app in a frame of the same origin (web-app.md WA-2). */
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
