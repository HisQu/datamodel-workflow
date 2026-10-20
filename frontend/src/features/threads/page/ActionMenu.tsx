import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import AppButton from "../../../ui/buttons/AppButton";
import DropdownChevron from "../../../ui/overlays/DropdownChevron";
import DropdownPopover from "../../../ui/overlays/DropdownPopover";

export interface ActionMenuItem {
  readonly id: string;
  readonly label: string;
  readonly onSelect: () => void;
  readonly disabled?: boolean;
}

interface ActionMenuProps {
  /** The button's text, and the menu's accessible name. */
  label: string;
  items: readonly ActionMenuItem[];
}

/**
 * A menu button (WAI-ARIA APG "Menu Button"): Enter, Space or the arrow keys open it on an
 * item; the arrows, Home and End move between items; Escape closes it and returns to the
 * button; Tab or a click outside closes it. Choosing an item closes the menu first.
 */
export default function ActionMenu({ label, items }: ActionMenuProps) {
  const [open, setOpen] = useState(false);
  const [focused, setFocused] = useState(0);
  const buttonId = useId();
  const menuId = useId();
  const anchorRef = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const enabled = items.flatMap((item, index) => (item.disabled === true ? [] : [index]));
  // An item disabled while the menu is open hands focus to the first enabled one.
  const active = enabled.includes(focused) ? focused : enabled[0];

  useEffect(() => {
    if (open && active !== undefined) {
      itemRefs.current[active]?.focus();
    }
  }, [open, active]);

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const closeOutside = (event: PointerEvent) => {
      if (event.target instanceof Node && anchorRef.current?.contains(event.target) !== true) {
        setOpen(false);
      }
    };
    document.addEventListener("pointerdown", closeOutside);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
    };
  }, [open]);

  if (items.length === 0) {
    return null;
  }

  const openAt = (index: number | undefined) => {
    if (index === undefined) {
      return;
    }
    setFocused(index);
    setOpen(true);
  };
  const close = () => {
    setOpen(false);
    document.getElementById(buttonId)?.focus();
  };
  const step = (by: 1 | -1) => {
    const position = active === undefined ? -1 : enabled.indexOf(active);
    setFocused(enabled[(position + by + enabled.length) % enabled.length] ?? focused);
  };

  const onButtonKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openAt(enabled[0]);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      openAt(enabled.at(-1));
    }
  };
  const onMenuKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const moves: Record<string, () => void> = {
      ArrowDown: () => { step(1); },
      ArrowUp: () => { step(-1); },
      Home: () => { setFocused(enabled[0] ?? focused); },
      End: () => { setFocused(enabled.at(-1) ?? focused); },
      Escape: close,
    };
    const move = moves[event.key];
    if (move !== undefined) {
      event.preventDefault();
      move();
    } else if (event.key === "Tab") {
      setOpen(false);
    }
  };

  return (
    <div ref={anchorRef} className="app-dropdown-anchor">
      <AppButton
        id={buttonId}
        variant="secondary"
        size="sm"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => { if (open) { setOpen(false); } else { openAt(enabled[0]); } }}
        onKeyDown={onButtonKeyDown}
      >
        {label}
        <DropdownChevron open={open} />
      </AppButton>
      <DropdownPopover open={open} align="left" width="sm">
        <div id={menuId} role="menu" aria-labelledby={buttonId} className="p-1" onKeyDown={onMenuKeyDown}>
          {items.map((item, index) => (
            <button
              key={item.id}
              ref={(element) => { itemRefs.current[index] = element; }}
              type="button"
              role="menuitem"
              tabIndex={index === active ? 0 : -1}
              disabled={item.disabled}
              className="app-nav-item block w-full px-3 py-1.5 text-left text-sm disabled:cursor-not-allowed disabled:opacity-40"
              onClick={() => {
                close();
                item.onSelect();
              }}
            >
              {item.label}
            </button>
          ))}
        </div>
      </DropdownPopover>
    </div>
  );
}
