// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import AnchoredTooltip from "./AnchoredTooltip";
import { useAnchoredTooltip } from "./useAnchoredTooltip";

let host: HTMLDivElement;
let root: Root;

function Probe({ buttonShown = true, hoverShown = true }: { buttonShown?: boolean; hoverShown?: boolean }) {
  const tooltip = useAnchoredTooltip<string>();
  return createElement(
    "div",
    null,
    buttonShown ? createElement("button", { id: "focused", ...tooltip.focusProps("focused note") }) : null,
    createElement("button", { id: "second", ...tooltip.focusProps("second note") }),
    hoverShown ? createElement("span", { id: "hovered", ...tooltip.hoverProps("hovered note") }) : null,
    createElement("span", { id: "lower", ...tooltip.hoverProps("lower note") }),
    createElement("output", null, tooltip.shown?.content ?? "none"),
    tooltip.shown === null
      ? null
      : createElement(AnchoredTooltip, {
          anchor: tooltip.shown.anchor,
          children: createElement("span", { id: "tooltip-text" }, tooltip.shown.content),
        }),
  );
}
const shown = () => host.querySelector("output")?.textContent;
const element = (id: string) => {
  const found = host.querySelector<HTMLElement>(`#${id}`);
  if (found === null) throw new Error(`Missing #${id}`);
  return found;
};
const step = async (action: () => void) => {
  await act(async () => {
    action();
    await Promise.resolve();
  });
};
const tooltipElement = () => {
  const found = document.querySelector<HTMLElement>(".app-anchored-tooltip");
  if (found === null) throw new Error("Missing tooltip");
  return found;
};
const move = async (from: Element, to: Element, point = { clientX: 0, clientY: 0 }) => {
  await step(() => {
    from.dispatchEvent(new PointerEvent("pointerout", { bubbles: true, relatedTarget: to, ...point }));
    to.dispatchEvent(new PointerEvent("pointerover", { bubbles: true, relatedTarget: from, ...point }));
    // S2: native compatibility mouse events truncate the fractional pointer coordinates.
    const mousePoint = { clientX: Math.floor(point.clientX), clientY: Math.floor(point.clientY) };
    from.dispatchEvent(new MouseEvent("mouseout", { bubbles: true, relatedTarget: to, ...mousePoint }));
    to.dispatchEvent(new MouseEvent("mouseover", { bubbles: true, relatedTarget: from, ...mousePoint }));
  });
};
const track = async (target: Element, point: { clientX: number; clientY: number }) => {
  await step(() => {
    target.dispatchEvent(new PointerEvent("pointermove", { bubbles: true, ...point }));
    target.dispatchEvent(
      new MouseEvent("mousemove", {
        bubbles: true,
        clientX: Math.floor(point.clientX),
        clientY: Math.floor(point.clientY),
      }),
    );
  });
};

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await step(() => {
    root.render(createElement(Probe));
  });
});
afterEach(async () => {
  await step(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
});

it("shows hover over focus, and keeps the focused note when the pointer leaves", async () => {
  await step(() => {
    element("focused").focus();
  });
  expect(shown()).toBe("focused note");
  await step(() => {
    element("hovered").dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
  });
  expect(shown()).toBe("hovered note");
  await move(element("hovered"), document.body);
  expect(shown()).toBe("focused note");
});

// Spec: the 3 Dec session at 360 px: after a click on "Neue Datenveröffentlichung" its tooltip stayed over the term search.
// Focus from a press shows no tooltip, as `:focus-visible` would not; focus from the keyboard still does.
it("shows no note for focus a press gave, and shows it for keyboard focus after the press is over", async () => {
  await step(() => {
    element("focused").dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));
    element("focused").focus();
  });
  expect(shown()).toBe("none");
  await step(() => {
    element("focused").blur();
  });
  await step(() => {
    element("focused").focus();
  });
  expect(shown()).toBe("focused note");
  // Pressing another control while this one has the focus (Sol r1 S7): that one's press counts too.
  await step(() => {
    element("second").dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));
    element("second").focus();
  });
  expect(shown()).toBe("none");
});

it("stays with its element when a pane scrolls, as focusing scrolls it into view", async () => {
  await step(() => {
    element("focused").focus();
  });
  await step(() => {
    host.dispatchEvent(new Event("scroll"));
  });
  expect(shown()).toBe("focused note");
});

it("closes on Escape", async () => {
  await step(() => {
    element("focused").focus();
  });
  await step(() => {
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
  });
  expect(shown()).toBe("none");
});

// Spec: a tooltip keeps to the window and its longer text scrolls (search help, 16 Nov); with the
// focus on its element, the keys scroll that text and the tooltip stays (WCAG 2.1.1, 1.4.13: the
// focus never has to move into it, which would close it). A text that fits leaves the keys alone.
it("scrolls a long text by key while its element has the focus, and stays open", async () => {
  await step(() => {
    element("focused").focus();
  });
  const surface = tooltipElement().firstElementChild as HTMLElement;
  const press = async (key: string) => {
    const event = new KeyboardEvent("keydown", { key, cancelable: true });
    await step(() => {
      window.dispatchEvent(event);
    });
    return event.defaultPrevented;
  };
  expect(await press("ArrowDown")).toBe(false);
  Object.defineProperty(surface, "scrollHeight", { configurable: true, value: 500 });
  Object.defineProperty(surface, "clientHeight", { configurable: true, value: 100 });
  expect(await press("ArrowDown")).toBe(true);
  expect(surface.scrollTop).toBe(40);
  await press("PageDown");
  expect(surface.scrollTop).toBe(130);
  await press("Home");
  expect(surface.scrollTop).toBe(0);
  expect(shown()).toBe("focused note");
});

// Spec: Sol r2 (16 Nov): an element at the window's bottom shows its text above it, where there
// is room, and the gap between them keeps hover alive as it does below (WCAG 1.4.13).
it("shows its text above an element at the window's bottom, and keeps hover through the gap under it", async () => {
  const anchor = element("hovered");
  const bottom = window.innerHeight;
  vi.spyOn(anchor, "getBoundingClientRect").mockReturnValue(new DOMRect(10, bottom - 30, 20, 20));
  await move(document.body, anchor);
  const tooltip = tooltipElement();
  expect(tooltip.getAttribute("data-side")).toBe("above");
  expect(tooltip.style.bottom).toBe("30px");
  const surface = tooltip.firstElementChild;
  if (surface === null) throw new Error("Missing tooltip surface");
  vi.spyOn(tooltip, "getBoundingClientRect").mockReturnValue(new DOMRect(10, bottom - 64, 100, 34));
  vi.spyOn(surface, "getBoundingClientRect").mockReturnValue(new DOMRect(10, bottom - 64, 100, 30));
  await move(anchor, document.body, { clientX: 50, clientY: bottom - 32 });
  await track(document.body, { clientX: 50, clientY: bottom - 32 });
  expect(shown()).toBe("hovered note");
  await track(document.body, { clientX: 200, clientY: bottom - 32 });
  expect(shown()).toBe("none");
});

// Spec: Sol r3 (16 Nov): in a narrow window a tooltip wraps to the room between its element and
// the far edge, so none of its text lies past the window.
it("keeps a tooltip's width within the window's room across from its element", async () => {
  const anchor = element("hovered");
  vi.spyOn(anchor, "getBoundingClientRect").mockReturnValue(new DOMRect(201, 100, 16, 16));
  vi.stubGlobal("innerWidth", 500);
  await move(document.body, anchor);
  expect(tooltipElement().style.left).toBe("201px");
  expect(tooltipElement().style.maxWidth).toBe("min(26rem, 291px)");
});

it("goes with its element when a render removes it", async () => {
  await step(() => {
    element("focused").focus();
  });
  await step(() => {
    root.render(createElement(Probe, { buttonShown: false }));
  });
  expect(shown()).toBe("none");
});

// Spec: WCAG 2.1 1.4.13 and the hoverable-tooltip brief: entering the tooltip keeps it
// visible; leaving both the tooltip and anchor dismisses it.
it("keeps the note while the pointer moves onto its tooltip, within it and back to the anchor", async () => {
  const anchor = element("hovered");
  await move(document.body, anchor);
  const tooltip = tooltipElement();
  await move(anchor, tooltip);
  expect(shown()).toBe("hovered note");
  expect(tooltip.isConnected).toBe(true);
  const text = tooltip.querySelector("span");
  if (text === null) throw new Error("Missing tooltip text");
  await move(tooltip, text);
  expect(shown()).toBe("hovered note");
  await move(text, anchor);
  expect(shown()).toBe("hovered note");
  await move(anchor, tooltipElement());
  await move(tooltipElement(), document.body);
  expect(shown()).toBe("none");
  expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
});

// Spec: WCAG 2.1 1.4.13: Escape dismisses the tooltip without moving pointer or focus.
it("dismisses a hovered tooltip with Escape, consumes the key and stays closed", async () => {
  await move(document.body, element("hovered"));
  const tooltip = tooltipElement();
  await move(element("hovered"), tooltip);
  expect(tooltip.isConnected).toBe(true);
  const escape = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
  await step(() => {
    window.dispatchEvent(escape);
  });
  expect(escape.defaultPrevented).toBe(true);
  expect(shown()).toBe("none");
  await move(tooltip, document.body);
  expect(shown()).toBe("none");
});

// Spec: the brief preserves removed-anchor cleanup, including while hovering its portal.
it("removes a hovered tooltip when its anchor is removed", async () => {
  await move(document.body, element("hovered"));
  await move(element("hovered"), tooltipElement());
  expect(shown()).toBe("hovered note");
  await step(() => {
    root.render(createElement(Probe, { hoverShown: false }));
  });
  expect(shown()).toBe("none");
  expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
});

// Spec: S1's gap must pass clicks through, while WCAG 1.4.13 still permits traversal.
it("keeps hover through a hit-test-free gap and closes when the pointer leaves that gap", async () => {
  const anchor = element("hovered");
  await move(document.body, anchor);
  const tooltip = tooltipElement();
  const surface = tooltip.firstElementChild;
  if (surface === null) throw new Error("Missing tooltip surface");
  vi.spyOn(tooltip, "getBoundingClientRect").mockReturnValue(new DOMRect(10, 20, 100, 34));
  vi.spyOn(surface, "getBoundingClientRect").mockReturnValue(new DOMRect(10, 24, 100, 30));
  await move(anchor, document.body, { clientX: 50, clientY: 22 });
  await track(document.body, { clientX: 50, clientY: 22 });
  expect(shown()).toBe("hovered note");
  await track(document.body, { clientX: 200, clientY: 22 });
  expect(shown()).toBe("none");
  // Spec: S2's real provider link ends at y=135.5; WCAG 1.4.13 requires traversal
  // despite compatibility MouseEvents reporting y=135 at that boundary.
  // preserves fractional pointer coordinates when leaving the anchor and tracking through the gap.
  {
    const anchor = element("hovered");
    await move(document.body, anchor);
    const tooltip = tooltipElement();
    const surface = tooltip.firstElementChild;
    if (surface === null) throw new Error("Missing tooltip surface");
    vi.spyOn(tooltip, "getBoundingClientRect").mockReturnValue(new DOMRect(921.640625, 135.5, 210.25, 34));
    vi.spyOn(surface, "getBoundingClientRect").mockReturnValue(new DOMRect(921.640625, 139.5, 210.25, 30));
    const point = { clientX: 1027, clientY: 135.5 };
    await move(anchor, document.body, point);
    expect(shown()).toBe("hovered note");
    await track(document.body, point);
    expect(shown()).toBe("hovered note");
    await move(document.body, surface, { clientX: 1027, clientY: 140.5 });
    await move(surface, document.body, point);
    expect(shown()).toBe("hovered note");
    await track(document.body, { clientX: 1200, clientY: 135.5 });
    expect(shown()).toBe("none");
  }
});

// Spec: visual review of 25 Nov (SHELL-R2-3) and its code review: a tab's card sits under every row of tabs; on the way
// to it the pointer crosses a lower tab, which takes over only once the pointer moves on it otherwise than towards the card.
it("keeps the shown tooltip while the pointer crosses another of its elements towards it, and lets that one take over after", async () => {
  const upper = element("hovered");
  const lower = element("lower");
  await move(document.body, upper);
  const tooltip = tooltipElement();
  const surface = tooltip.firstElementChild;
  if (surface === null) throw new Error("Missing tooltip surface");
  vi.spyOn(tooltip, "getBoundingClientRect").mockReturnValue(new DOMRect(10, 20, 100, 60));
  vi.spyOn(surface, "getBoundingClientRect").mockReturnValue(new DOMRect(10, 50, 100, 30));
  // The crossing's own events carry no direction (Sol r2 S1), and may come before its move (Sol r3 S1): after a move
  // across the upper tab, the pointer goes down across the lower one.
  await track(upper, { clientX: 50, clientY: 30 });
  await track(upper, { clientX: 54, clientY: 30 });
  await move(upper, lower, { clientX: 54, clientY: 35 });
  expect(shown()).toBe("hovered note");
  await track(lower, { clientX: 54, clientY: 35 });
  expect(shown()).toBe("hovered note");
  await track(lower, { clientX: 58, clientY: 35 });
  expect(shown()).toBe("lower note");
});
