import React, { useMemo, useState } from "react";
import { DownloadFormat } from "../../utils/download";
import IconButton from "./IconButton";
import AppButton from "./AppButton";
import { ArrowDownTrayIcon } from "@heroicons/react/24/outline";

interface DownloadMenuProps {
  label?: string;
  iconOnly?: boolean;
  disabled?: boolean;
  busy?: boolean;
  defaultFilename?: string;
  onSelectFormat: (format: DownloadFormat) => void | Promise<void>;
}

const FORMAT_ITEMS: Array<{ value: DownloadFormat; label: string }> = [
  { value: "txt", label: "Plain text (.txt)" },
  { value: "md", label: "Markdown (.md)" },
  { value: "json", label: "JSON (.json)" },
];

export default function DownloadMenu({
  label = "Download",
  iconOnly = false,
  disabled = false,
  busy = false,
  defaultFilename,
  onSelectFormat,
}: DownloadMenuProps) {
  const [open, setOpen] = useState(false);

  const trigger = useMemo(() => {
    if (iconOnly) {
      return (
        <IconButton
          label={label}
          disabled={disabled || busy}
          className="app-icon-button-muted"
          onClick={() => setOpen((previous) => !previous)}
        >
          <ArrowDownTrayIcon className="h-5 w-5" />
        </IconButton>
      );
    }
    return (
      <AppButton
        variant="secondary"
        size="sm"
        disabled={disabled || busy}
        onClick={() => setOpen((previous) => !previous)}
      >
        <ArrowDownTrayIcon className="h-4 w-4" />
        {busy ? "Preparing…" : label}
      </AppButton>
    );
  }, [busy, disabled, iconOnly, label]);

  return (
    <div className="relative inline-flex">
      {trigger}
      {open ? (
        <div className="app-dropdown-panel absolute right-0 top-full z-40 mt-2 w-56 rounded-md border border-neutral-200 bg-white shadow-lg">
          <div className="px-3 py-2 text-xs text-neutral-500">
            {defaultFilename ? `Base: ${defaultFilename}` : "Choose a format"}
          </div>
          <ul className="divide-y divide-neutral-100">
            {FORMAT_ITEMS.map((item) => (
              <li key={item.value}>
                <button
                  type="button"
                  className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-neutral-50"
                  onClick={() => {
                    setOpen(false);
                    void onSelectFormat(item.value);
                  }}
                >
                  <span>{item.label}</span>
                  <ArrowDownTrayIcon className="h-4 w-4 text-neutral-400" />
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}