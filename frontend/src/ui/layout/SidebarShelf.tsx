import { ChevronDownIcon, ChevronRightIcon } from "@heroicons/react/24/outline";
import type { DragEvent, ReactNode } from "react";
import { useStoredOpen } from "./useStoredOpen";

interface SidebarShelfProps {
  /** Where this browser keeps it open or closed. */
  readonly storageKey: string;
  /** The heading, with its count. */
  readonly title: string;
  /** A second line under the heading, such as what in the shelf needs the person. */
  readonly note?: string | undefined;
  /** While a Thread is dragged over it: where it can be dropped. */
  readonly dropZone?: { onDragOver: (event: DragEvent) => void; onDrop: (event: DragEvent) => void } | undefined;
  /** The rows, given whether the shelf is open. */
  readonly children: (open: boolean) => ReactNode;
  /** Open until this browser keeps otherwise; closed by default. */
  readonly openByDefault?: boolean;
}

/**
 * A sidebar's shelf, as T3 Code's: a group of rows collapsed until opened, kept open or closed
 * in this browser (F44, F108): the Runs sidebar's shelves and the categories of a Workflow
 * list (#251). Closed, the rows a caller still shows, such as the open one, stay.
 */
export default function SidebarShelf({
  storageKey,
  title,
  note,
  dropZone,
  children,
  openByDefault = false,
}: SidebarShelfProps) {
  const [open, setOpen] = useStoredOpen(storageKey, openByDefault);
  return (
    <section {...dropZone} className={dropZone === undefined ? undefined : "rounded outline-dashed outline-1"}>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => {
          setOpen(!open);
        }}
        className="app-text-muted flex w-full items-center gap-1 rounded px-2 py-1 text-left text-xs font-semibold hover:underline"
      >
        {open ? (
          <ChevronDownIcon className="h-3 w-3" aria-hidden="true" />
        ) : (
          <ChevronRightIcon className="h-3 w-3" aria-hidden="true" />
        )}
        <span className="min-w-0 break-words">
          {title}
          {note === undefined ? null : <span className="block font-normal">{note}</span>}
        </span>
      </button>
      {children(open)}
    </section>
  );
}
