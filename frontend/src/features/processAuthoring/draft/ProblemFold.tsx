import { useState, type ReactNode } from "react";
import ExpandableSection from "../../../ui/layout/ExpandableSection";

interface ProblemFoldProps {
  title: string;
  /** The check finds a problem in what the fold holds: it stays open, so nobody hunts for the error. */
  holdsProblem: boolean;
  children: ReactNode;
}

/** A part of an authoring form a newcomer needs later, folded by default (UI standard point 5, the walk of 14 Dec). */
export default function ProblemFold({ title, holdsProblem, children }: ProblemFoldProps) {
  const [open, setOpen] = useState(false);
  return (
    <ExpandableSection title={title} expanded={open || holdsProblem} onToggle={() => { setOpen((shown) => !shown); }} persistAfterFirstExpand bodyClassName="space-y-3">
      {children}
    </ExpandableSection>
  );
}
