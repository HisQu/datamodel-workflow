import type { ComponentType, ReactNode, SVGProps } from "react";

interface SidebarInboxCardProps {
  /** The heading, which also names the card for screen readers. */
  readonly title: string;
  readonly icon: ComponentType<SVGProps<SVGSVGElement>>;
  /** The rows, each a `li` that opens where its thing is decided. */
  readonly children: ReactNode;
}

/**
 * A card of things that wait for the person to decide, at the top of the Runs sidebar (Q-60, F108): host offers,
 * and requests for access they may grant. The caller shows none while nothing waits.
 */
export default function SidebarInboxCard({ title, icon: Icon, children }: SidebarInboxCardProps) {
  return (
    <section className="app-card space-y-1.5 p-2.5" aria-label={title}>
      <h3 className="app-title flex items-center gap-1.5 text-xs font-semibold">
        <Icon className="h-4 w-4" aria-hidden="true" />
        {title}
      </h3>
      <ul className="space-y-1">{children}</ul>
    </section>
  );
}
