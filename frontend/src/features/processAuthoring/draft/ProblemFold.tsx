import { useState, type ReactNode } from "react";
import ExpandableSection from "../../../ui/layout/ExpandableSection";

interface ProblemFoldProps {
  title: string;
  /** The check finds a problem in what the fold holds: it stays open, so nobody hunts for the error. */
  holdsProblem: boolean;
  /** Inside a row of small controls: a full-width line with a slim header, its controls side by side. */
  compact?: boolean;
  children: ReactNode;
}

/** A part of an authoring form a newcomer needs later, folded by default (UI standard point 5, the walk of 14 Dec). */
export default function ProblemFold({ title, holdsProblem, compact = false, children }: ProblemFoldProps) {
  const [open, setOpen] = useState(false);
  return (
    <ExpandableSection
      title={title}
      expanded={open || holdsProblem}
      onToggle={() => {
        setOpen((shown) => !shown);
      }}
      persistAfterFirstExpand
      {...(compact
        ? {
            className: "basis-full",
            headerClassName: "!px-3 !py-1.5",
            bodyClassName: "flex flex-wrap items-center gap-x-3 gap-y-1 !p-3",
          }
        : { bodyClassName: "space-y-3" })}
    >
      {children}
    </ExpandableSection>
  );
}
