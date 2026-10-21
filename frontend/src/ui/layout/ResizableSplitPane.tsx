import React, { useEffect, useRef, useState } from "react";
import { classNames } from "../styles/classNames";

interface ResizableSplitPaneProps {
  left: React.ReactNode;
  right: React.ReactNode;
  /** `false` shows the left pane alone, in the same place, so it keeps its state. */
  rightShown?: boolean;
  ariaLabel: string;
  storageKey: string;
  defaultLeftWidth?: number;
  minLeftWidth?: number;
  maxLeftWidth?: number;
  minLeftPaneSize?: string;
  keyboardStep?: number;
  className?: string;
  leftPaneClassName?: string;
  rightPaneClassName?: string;
}

const DEFAULT_LEFT_WIDTH = 50;
const DEFAULT_MIN_LEFT_WIDTH = 24;
const DEFAULT_MAX_LEFT_WIDTH = 70;
const DEFAULT_KEYBOARD_STEP = 4;

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function readStoredWidth(
  storageKey: string,
  defaultLeftWidth: number,
  minLeftWidth: number,
  maxLeftWidth: number
) {
  try {
    const value = window.localStorage.getItem(storageKey);
    const parsed = value ? Number(value) : NaN;
    return Number.isFinite(parsed)
      ? clamp(parsed, minLeftWidth, maxLeftWidth)
      : defaultLeftWidth;
  } catch {
    return defaultLeftWidth;
  }
}

export default function ResizableSplitPane({
  left,
  right,
  rightShown = true,
  ariaLabel,
  storageKey,
  defaultLeftWidth = DEFAULT_LEFT_WIDTH,
  minLeftWidth = DEFAULT_MIN_LEFT_WIDTH,
  maxLeftWidth = DEFAULT_MAX_LEFT_WIDTH,
  minLeftPaneSize = "220px",
  keyboardStep = DEFAULT_KEYBOARD_STEP,
  className,
  leftPaneClassName,
  rightPaneClassName,
}: ResizableSplitPaneProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [leftWidth, setLeftWidth] = useState(() =>
    readStoredWidth(storageKey, defaultLeftWidth, minLeftWidth, maxLeftWidth)
  );
  const [isResizing, setIsResizing] = useState(false);
  const single = !rightShown;
  const widthInputs = `${storageKey}|${defaultLeftWidth}|${minLeftWidth}|${maxLeftWidth}`;
  const [readWidthInputs, setReadWidthInputs] = useState(widthInputs);
  if (readWidthInputs !== widthInputs) {
    setReadWidthInputs(widthInputs);
    setLeftWidth(readStoredWidth(storageKey, defaultLeftWidth, minLeftWidth, maxLeftWidth));
  }

  useEffect(() => {
    try {
      window.localStorage.setItem(storageKey, String(leftWidth));
    } catch {
      // Local storage is a convenience only.
    }
  }, [leftWidth, storageKey]);

  useEffect(() => {
    if (!isResizing) {
      return;
    }

    const previousCursor = document.body.style.cursor;
    const previousUserSelect = document.body.style.userSelect;
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";

    const handlePointerMove = (event: PointerEvent) => {
      const container = containerRef.current;
      if (!container) {
        return;
      }

      const rect = container.getBoundingClientRect();
      const nextWidth = ((event.clientX - rect.left) / rect.width) * 100;
      setLeftWidth(clamp(nextWidth, minLeftWidth, maxLeftWidth));
    };
    const handlePointerUp = () => { setIsResizing(false); };

    window.addEventListener("pointermove", handlePointerMove);
    window.addEventListener("pointerup", handlePointerUp);
    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("pointerup", handlePointerUp);
      document.body.style.cursor = previousCursor;
      document.body.style.userSelect = previousUserSelect;
    };
  }, [isResizing, maxLeftWidth, minLeftWidth]);

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      setLeftWidth((previous) => clamp(previous - keyboardStep, minLeftWidth, maxLeftWidth));
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      setLeftWidth((previous) => clamp(previous + keyboardStep, minLeftWidth, maxLeftWidth));
    } else if (event.key === "Home") {
      event.preventDefault();
      setLeftWidth(minLeftWidth);
    } else if (event.key === "End") {
      event.preventDefault();
      setLeftWidth(maxLeftWidth);
    }
  };

  return (
    <div
      ref={containerRef}
      className={classNames(
        "grid",
        !single && "gap-4 lg:grid-cols-[minmax(var(--split-left-min),var(--split-left-width))_12px_minmax(0,1fr)] lg:gap-0",
        isResizing && "select-none",
        className
      )}
      style={
        {
          "--split-left-width": `${leftWidth}%`,
          "--split-left-min": minLeftPaneSize,
        } as React.CSSProperties
      }
    >
      <div className={classNames("min-w-0", leftPaneClassName)}>{left}</div>
      {single ? null : (
        <>
          <div
            role="separator"
            aria-orientation="vertical"
            aria-valuemin={minLeftWidth}
            aria-valuemax={maxLeftWidth}
            aria-valuenow={Math.round(leftWidth)}
            aria-label={ariaLabel}
            tabIndex={0}
            title={ariaLabel}
            onPointerDown={(event) => {
              event.preventDefault();
              // Captured, the pointer's moves reach this page even over a frame in the other pane.
              event.currentTarget.setPointerCapture(event.pointerId);
              setIsResizing(true);
            }}
            onKeyDown={handleKeyDown}
            className={classNames(
              "app-resize-handle hidden w-1 cursor-col-resize select-none rounded-full focus:outline-none focus:ring-2 lg:block lg:justify-self-center",
              isResizing && "bg-[var(--app-accent)]"
            )}
          />
          <div className={classNames("min-w-0", rightPaneClassName)}>{right}</div>
        </>
      )}
    </div>
  );
}
