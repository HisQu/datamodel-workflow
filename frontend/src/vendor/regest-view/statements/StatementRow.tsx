import type { ReactNode } from "react";

/** One property and its values; the caller owns term names, readings and navigation. */
export default function StatementRow({ property, children }: { property: ReactNode; children: ReactNode }) {
  return <div className="contents">
    <dt className="app-text-muted app-row-key">{property}</dt>
    <dd className="min-w-0">{children}</dd>
  </div>;
}
