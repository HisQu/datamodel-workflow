import type { ReactNode } from "react";
import { classNames } from "../styles/classNames";
import { suggestionOptionId } from "./suggestionNavigation";

interface SuggestionListProps<T> {
  /** The list's ID, for the field's `aria-controls`; option IDs derive from it. */
  id: string;
  label: string;
  items: readonly T[];
  activeIndex: number;
  itemKey: (item: T) => string;
  renderItem: (item: T) => ReactNode;
  onChoose: (item: T) => void;
  /** Where the list sits beside its field: above or below it. */
  placement: "above" | "below";
}

/**
 * The suggestions for what is typed in a field (WAI-ARIA APG "Combobox", list popup). The
 * field keeps the focus and names the active option with `suggestionOptionId`; Up and Down
 * move with `nextSuggestionIndex`. A pointer chooses without taking the focus.
 */
export default function SuggestionList<T>({ id, label, items, activeIndex, itemKey, renderItem, onChoose, placement }: SuggestionListProps<T>) {
  return (
    <ul id={id} role="listbox" aria-label={label} className={classNames("app-dropdown-panel absolute left-0 z-20 max-h-48 w-64 overflow-y-auto p-1", placement === "above" ? "bottom-full mb-1" : "top-full mt-1")}>
      {items.map((item, index) => (
        <li
          key={itemKey(item)}
          id={suggestionOptionId(id, index)}
          role="option"
          aria-selected={index === activeIndex}
          className={classNames("app-nav-item cursor-pointer px-2 py-1 text-sm", index === activeIndex && "app-nav-item-active")}
          onMouseDown={(event) => {
            event.preventDefault();
            onChoose(item);
          }}
        >
          {renderItem(item)}
        </li>
      ))}
    </ul>
  );
}
