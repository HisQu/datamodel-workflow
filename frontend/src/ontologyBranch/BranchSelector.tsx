import React, { useEffect, useMemo, useRef, useState } from "react";
import { ArrowDownTrayIcon, PlusIcon } from "@heroicons/react/20/solid";
import DropdownChevron from "../components/ui/DropdownChevron";
import DropdownPopover from "../components/ui/DropdownPopover";
import { classNames } from "../components/ui/classNames";
import { useOntologyBranch } from "./OntologyBranchContext";
import CreateOntologyBranchDialog from "./CreateOntologyBranchDialog";
import ImportOntologyBranchDialog from "./ImportOntologyBranchDialog";

interface BranchSelectorProps {
  label: string;
  createLabel: string;
  importLabel: string;
}

export default function BranchSelector({
  label,
  createLabel,
  importLabel,
}: BranchSelectorProps) {
  const {
    activeBranch,
    activeBranchInfo,
    branches,
    loading,
    error,
    setActiveBranch,
  } = useOntologyBranch();
  const [open, setOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const activeLabel = useMemo(
    () => activeBranchInfo?.branch_name || activeBranch,
    [activeBranch, activeBranchInfo]
  );

  useEffect(() => {
    const closeDropdown = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", closeDropdown);
    return () => document.removeEventListener("mousedown", closeDropdown);
  }, []);

  return (
    <>
      <div className="app-dropdown-anchor" ref={containerRef}>
        <button
          type="button"
          className="app-topbar-action app-topbar-nav-button max-w-[15rem]"
          onClick={() => setOpen((previous) => !previous)}
          disabled={loading}
          title={error || activeLabel}
          aria-label={label}
        >
          <span className="app-text-muted">{label}</span>
          <span className="truncate">{activeLabel}</span>
          <DropdownChevron open={open} />
        </button>

        <DropdownPopover open={open} align="right" width="md">
          <div className="flex max-h-[min(28rem,calc(100vh-5rem))] flex-col py-1">
            <div className="min-h-0 overflow-y-auto overscroll-contain">
              {branches.map((branch) => (
                <button
                  key={branch.branch_slug}
                  type="button"
                  className={classNames(
                    "flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm transition",
                    branch.branch_slug === activeBranch
                      ? "app-surface-muted app-text-accent"
                      : "app-text hover:opacity-80"
                  )}
                  onClick={() => {
                    setActiveBranch(branch.branch_slug);
                    setOpen(false);
                  }}
                >
                  <span className="min-w-0">
                    <span className="block truncate">
                      {branch.branch_name || branch.branch_slug}
                    </span>
                    <span className="app-text-muted block truncate text-xs">
                      {branch.branch_slug}
                    </span>
                  </span>
                </button>
              ))}

              {error ? <p className="app-error-text px-3 py-2 text-xs">{error}</p> : null}
            </div>

            <div className="app-divider-top mt-1 pt-1">
              <button
                type="button"
                className="app-text flex w-full items-center gap-2 px-3 py-2 text-left text-sm transition hover:opacity-80"
                onClick={() => {
                  setOpen(false);
                  setImportOpen(true);
                }}
              >
                <ArrowDownTrayIcon className="h-4 w-4" />
                <span>{importLabel}</span>
              </button>
              <button
                type="button"
                className="app-text flex w-full items-center gap-2 px-3 py-2 text-left text-sm transition hover:opacity-80"
                onClick={() => {
                  setOpen(false);
                  setCreateOpen(true);
                }}
              >
                <PlusIcon className="h-4 w-4" />
                <span>{createLabel}</span>
              </button>
            </div>
          </div>
        </DropdownPopover>
      </div>

      <CreateOntologyBranchDialog
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
      />
      <ImportOntologyBranchDialog
        isOpen={importOpen}
        onClose={() => setImportOpen(false)}
      />
    </>
  );
}
