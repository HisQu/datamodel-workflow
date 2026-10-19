import type { ReactNode } from "react";

/** One titled part of an authoring form, with a short line that says what it is for. */
export default function FormSection({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="app-card space-y-3 p-4">
      <header className="space-y-0.5">
        <h3 className="app-title text-sm font-semibold">{title}</h3>
        {hint === undefined ? null : <p className="app-help-text text-xs">{hint}</p>}
      </header>
      {children}
    </section>
  );
}
