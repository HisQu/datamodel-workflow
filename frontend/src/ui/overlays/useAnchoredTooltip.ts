import {
  useEffect,
  useId,
  useReducer,
  useRef,
  useState,
  type FocusEvent,
  type MouseEvent,
  type PointerEvent,
} from "react";

function isHoverTarget(
  target: EventTarget | null,
  point: { clientX: number; clientY: number },
  owner: string,
): boolean {
  if (target === null) return false;
  if (target instanceof Element && target.closest("[data-tooltip-owner]")?.getAttribute("data-tooltip-owner") === owner)
    return true;
  return inCorridor(point, owner);
}

/** Whether `point` lies between the anchor of the tooltip `owner` shows and its text. */
function inCorridor(point: { clientX: number; clientY: number }, owner: string): boolean {
  const tooltip = [...document.querySelectorAll(".app-anchored-tooltip")].find(
    (element) => element.getAttribute("data-tooltip-owner") === owner,
  );
  const surface = tooltip?.firstElementChild;
  if (tooltip === undefined || surface === null || surface === undefined) return false;
  const bounds = tooltip.getBoundingClientRect();
  const text = surface.getBoundingClientRect();
  // This corridor, between the anchor and the text above or below it, keeps hover alive
  // without putting a hit target over the controls it covers.
  return (
    point.clientX >= bounds.left &&
    point.clientX < bounds.right &&
    ((point.clientY >= bounds.top && point.clientY < text.top) ||
      (point.clientY >= text.bottom && point.clientY < bounds.bottom))
  );
}

/** Whether the pointer at `point`, between the shown tooltip's anchor and its text, is still heading for the text. */
function headingForText(point: { clientX: number; clientY: number }, rise: number, owner: string): boolean {
  const side = document
    .querySelector(`.app-anchored-tooltip[data-tooltip-owner="${CSS.escape(owner)}"]`)
    ?.getAttribute("data-side");
  return inCorridor(point, owner) && (side === "above" ? rise < 0 : rise > 0);
}

/** How far a key scrolls a tooltip's text: a line, or most of what it shows. */
const LINE_SCROLL = 40;
const PAGE_SCROLL_SHARE = 0.9;

/** Where a key moves a tooltip's text, or `null` for a key that doesn't scroll. */
function scrolledTop(key: string, surface: Element): number | null {
  const page = surface.clientHeight * PAGE_SCROLL_SHARE;
  switch (key) {
    case "ArrowDown":
      return surface.scrollTop + LINE_SCROLL;
    case "ArrowUp":
      return surface.scrollTop - LINE_SCROLL;
    case "PageDown":
      return surface.scrollTop + page;
    case "PageUp":
      return surface.scrollTop - page;
    case "Home":
      return 0;
    case "End":
      return surface.scrollHeight;
    default:
      return null;
  }
}

/** The text surface of the tooltip `owner` shows, if it is longer than its room and so scrolls. */
function scrollingSurface(owner: string): Element | null {
  const tooltip = [...document.querySelectorAll(".app-anchored-tooltip")].find(
    (element) => element.getAttribute("data-tooltip-owner") === owner,
  );
  const surface = tooltip?.firstElementChild ?? null;
  return surface !== null && surface.scrollHeight > surface.clientHeight ? surface : null;
}

export interface ShownTooltip<T> {
  readonly content: T;
  /** The hovered or focused element; the tooltip is placed under it on every render. */
  readonly anchor: Element;
}

/**
 * When an `AnchoredTooltip` shows, and what it says: while its element is hovered or
 * focused, or while the pointer is over its tooltip. Hover wins over focus, and leaving
 * one keeps the other. It follows its element when a pane scrolls or the window resizes,
 * and Escape dismisses it (WCAG 1.4.13). A text longer than the window's room scrolls
 * inside its tooltip: by wheel over it, and while its element has the focus, by the arrow,
 * Page and Home and End keys, so the focus stays and the tooltip with it. An
 * element a render removes, such as an action that went away, takes its tooltip with it.
 * `content` says which element's text to show, for a tooltip shared by several; one
 * element alone needs none.
 */
export function useAnchoredTooltip<T = void>() {
  const owner = useId();
  const [hovered, setHovered] = useState<ShownTooltip<T> | null>(null);
  const [focused, setFocused] = useState<ShownTooltip<T> | null>(null);
  const [, follow] = useReducer((tick: number) => tick + 1, 0);
  const candidate = hovered ?? focused;
  const shown = candidate?.anchor.isConnected ? candidate : null;
  const open = shown !== null;
  const anchor = shown?.anchor ?? null;
  // Another of its elements the pointer crossed on the way to the shown text (a lower row of tabs), and where the
  // pointer last moved, from where: its last move's direction says whether it heads for the text.
  const crossed = useRef<ShownTooltip<T> | null>(null);
  // The element a press is focusing: focus from a click or tap shows no tooltip, as `:focus-visible` would not,
  // so none stays over what the person moves on to (3 Dec, 360 px: it covered the term search).
  const pressed = useRef<Element | null>(null);
  const motion = useRef<{ clientY: number; rise: number } | null>(null);
  // The entering event may come before or after its own move: a whole pixel from the last move is this move's direction.
  const rise = (point: { clientY: number }) => {
    const last = motion.current;
    if (last === null) return 0;
    return Math.abs(point.clientY - last.clientY) >= 1 ? point.clientY - last.clientY : last.rise;
  };

  // A render that removes the element ran the check above while it was still there, and no
  // event says it left; render again once it has, so its tooltip goes with it.
  useEffect(() => {
    if (anchor === null) {
      return;
    }
    const observer = new MutationObserver(() => {
      if (!anchor.isConnected) follow();
    });
    observer.observe(document.body, { childList: true, subtree: true });
    return () => {
      observer.disconnect();
    };
  }, [anchor]);

  useEffect(() => {
    if (!open || anchor === null) {
      return;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        // This Escape dismissed the tooltip; nothing else acts on it, such as a page's Back (F87).
        event.preventDefault();
        setHovered(null);
        setFocused(null);
        return;
      }
      const surface = document.activeElement === anchor ? scrollingSurface(owner) : null;
      const top = surface === null ? null : scrolledTop(event.key, surface);
      if (surface === null || top === null) return;
      event.preventDefault();
      surface.scrollTop = top;
    };
    // Pointer events retain fractional CSS coordinates; compatibility mouse events don't.
    const leaveHoverArea = (event: globalThis.PointerEvent) => {
      const target = event.type === "pointerout" ? event.relatedTarget : event.target;
      if (!isHoverTarget(target, event, owner)) {
        setHovered(null);
      }
    };
    const trackMotion = (event: globalThis.PointerEvent) => {
      motion.current = { clientY: event.clientY, rise: event.clientY - (motion.current?.clientY ?? event.clientY) };
    };
    document.addEventListener("pointermove", trackMotion, true);
    // The tooltip is portalled; its pointer events don't pass through the anchor.
    document.addEventListener("pointerout", leaveHoverArea);
    document.addEventListener("pointermove", leaveHoverArea);
    // Capture, so scrolling any pane moves it along, not only the window.
    window.addEventListener("scroll", follow, true);
    window.addEventListener("resize", follow);
    // Capture too, so the tooltip has Escape and its scrolling keys before window-wide keys do.
    window.addEventListener("keydown", onKey, true);
    return () => {
      document.removeEventListener("pointerout", leaveHoverArea);
      document.removeEventListener("pointermove", leaveHoverArea);
      document.removeEventListener("pointermove", trackMotion, true);
      window.removeEventListener("scroll", follow, true);
      window.removeEventListener("resize", follow);
      window.removeEventListener("keydown", onKey, true);
    };
  }, [open, anchor, owner]);

  return {
    shown,
    hoverProps: (content: T) => ({
      "data-tooltip-owner": owner,
      onMouseEnter: (event: MouseEvent) => {
        const next = { content, anchor: event.currentTarget };
        crossed.current = null;
        // On the way to a shown tooltip the pointer may cross another of its elements: that one takes over once the
        // pointer moves on it otherwise than towards the text.
        if (hovered !== null && hovered.anchor !== next.anchor && headingForText(event, rise(event), owner))
          crossed.current = next;
        else setHovered(next);
      },
      onMouseMove: (event: MouseEvent) => {
        const next = crossed.current;
        if (next?.anchor !== event.currentTarget || headingForText(event, rise(event), owner)) return;
        crossed.current = null;
        setHovered(next);
      },
      onPointerLeave: (event: PointerEvent) => {
        if (crossed.current?.anchor === event.currentTarget) crossed.current = null;
        if (!isHoverTarget(event.relatedTarget, event, owner)) setHovered(null);
      },
    }),
    focusProps: (content: T) => ({
      "data-tooltip-owner": owner,
      onPointerDown: (event: Pick<PointerEvent, "currentTarget">) => {
        pressed.current = event.currentTarget;
      },
      onFocus: (event: Pick<FocusEvent, "currentTarget">) => {
        // The press is used up here, not on blur: pressing another control blurs this one before that one takes the focus.
        if (pressed.current === event.currentTarget) {
          pressed.current = null;
          return;
        }
        setFocused({ content, anchor: event.currentTarget });
      },
      onBlur: () => {
        setFocused(null);
      },
    }),
  };
}
