import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

/**
 * A reading round's statements after its entities, under one heading as the entities have, the jump line's
 * `regest-statements` (the round's picture review, 18 Dec: headed by their text's name, they repeated the text box's
 * heading). A part's name only tells several parts apart.
 */
export default function StatementsSection({ parts, nameOf, statementsOf }: { parts: readonly string[]; nameOf: (part: string) => string | undefined; statementsOf: (part: string) => ReactNode }) {
  const { t } = useTranslation();
  if (parts.length === 0) return null;
  return (
    <section id="regest-statements" aria-labelledby="regest-statements-title" className="space-y-3 py-3">
      <h3 id="regest-statements-title" className="app-title text-base font-semibold">{t("sources.document.added.statements")}</h3>
      {parts.map((part) => (
        <div key={part} className="space-y-1">
          {parts.length > 1 ? <h4 className="app-label text-xs uppercase tracking-wide">{nameOf(part)}</h4> : null}
          {statementsOf(part)}
        </div>
      ))}
    </section>
  );
}
