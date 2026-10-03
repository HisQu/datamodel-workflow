import { ChevronDownIcon, ChevronRightIcon } from "@heroicons/react/20/solid";

interface TreeExpandToggleProps {
  expanded: boolean;
  label: string;
  onClick: () => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export function TreeExpandToggle({ expanded, label, onClick, t }: TreeExpandToggleProps) {
  return <button type="button" className="app-button app-button-ghost app-button-xs h-6 w-6 p-0"
    onClick={onClick} aria-expanded={expanded}
    aria-label={t(expanded ? "ontologyViewer.collapseEntity" : "ontologyViewer.expandEntity", { name: label })}>
    {expanded ? <ChevronDownIcon className="h-4 w-4" aria-hidden="true" />
      : <ChevronRightIcon className="h-4 w-4" aria-hidden="true" />}
  </button>;
}
