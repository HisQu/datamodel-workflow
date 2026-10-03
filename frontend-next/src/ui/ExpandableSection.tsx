import React from "react";
import { ChevronDownIcon, ChevronRightIcon } from "@heroicons/react/24/outline";

interface ExpandableSectionProps {
  title: string;
  expanded: boolean;
  onToggle: () => void;
  headerActions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  headerClassName?: string;
  bodyClassName?: string;
  persistAfterFirstExpand?: boolean;
}

export default function ExpandableSection({
  title,
  expanded,
  onToggle,
  headerActions,
  children,
  className = "",
  headerClassName = "",
  bodyClassName = "",
  persistAfterFirstExpand = false,
}: ExpandableSectionProps) {
  const [hasExpandedOnce, setHasExpandedOnce] = React.useState(expanded);

  React.useEffect(() => {
    if (expanded) {
      setHasExpandedOnce(true);
    }
  }, [expanded]);

  const shouldRenderBody = expanded || (persistAfterFirstExpand && hasExpandedOnce);

  return (
    <section className={`app-card ${className}`}>
      <div className={`app-surface-muted flex items-center justify-between p-4 ${headerClassName}`}>
        <button
          type="button"
          onClick={onToggle}
          className="app-modal-title flex items-center gap-2 text-left text-sm font-semibold"
        >
          {expanded ? <ChevronDownIcon className="h-4 w-4" /> : <ChevronRightIcon className="h-4 w-4" />}
          {title}
        </button>
        {headerActions ? <div className="flex items-center gap-3">{headerActions}</div> : null}
      </div>
      {shouldRenderBody ? (
        <div
          className={`app-divider-top app-surface p-4 ${expanded ? "" : "hidden"} ${bodyClassName}`}
          aria-hidden={!expanded}
        >
          {children}
        </div>
      ) : null}
    </section>
  );
}
