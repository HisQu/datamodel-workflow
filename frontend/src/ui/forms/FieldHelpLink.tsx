import type { ReactNode } from "react";
import { QuestionMarkCircleIcon } from "@heroicons/react/24/outline";

interface FieldHelpLinkProps {
  /** The help article, such as a page of the guide with its anchor. */
  href: string;
  /** The question the article answers, such as "What must the folder look like?". */
  children: ReactNode;
}

/**
 * A link beside a field's label to the article that explains what the field needs
 * (web-app.md WA-5, F7); it opens in a new tab so the form keeps its input. Pass it as
 * Field's or FieldGroup's `actions`.
 */
export default function FieldHelpLink({ href, children }: FieldHelpLinkProps) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className="app-link inline-flex items-center gap-1 text-xs">
      <QuestionMarkCircleIcon className="h-4 w-4" aria-hidden="true" />
      {children}
    </a>
  );
}
