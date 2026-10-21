import { useTranslation } from "react-i18next";
import type { InstanceStatement } from "../../../api/data/knowledgeDataDecoders";
import { readableTriple } from "../../../shared/formatting/triples";

/**
 * The statements of an instance-data result (knowledge-data.md K-9): what each says, then
 * the passage of the source that says it, with the triples as technical details.
 */
export default function InstanceStatements({ statements }: { statements: readonly InstanceStatement[] }) {
  const { t } = useTranslation();
  return (
    <section className="app-card space-y-2 p-3" aria-labelledby="instance-statements">
      <h3 id="instance-statements" className="app-title text-base font-semibold">
        {t("data.extraction.instanceStatements", { count: statements.length })}
      </h3>
      <p className="app-text-muted text-xs">{t("data.extraction.instanceHint")}</p>
      <ol className="space-y-2">
        {statements.map((statement) => (
          <li key={statement.number} className="app-surface space-y-1 rounded border p-2 text-sm">
            <p className="app-text-muted text-xs">{t("data.extraction.saysTriples")}</p>
            <ul className="font-mono text-xs">
              {statement.triples.map((triple) => (
                <li key={triple}>{readableTriple(triple)}</li>
              ))}
            </ul>
            {statement.evidence.map((span) => (
              <blockquote key={`${span.segment}-${span.start}`} className="border-l-2 pl-2">
                <span className="font-semibold">“{span.quote}”</span>
                <span className="app-text-muted block font-mono text-xs">
                  {span.segment.split("#")[1]}, {span.start}–{span.end}
                </span>
              </blockquote>
            ))}
            {statement.note === "" ? null : <p className="app-text-muted text-xs">{statement.note}</p>}
            <details>
              <summary className="app-text-muted cursor-pointer text-xs">{t("data.extraction.showTriples")}</summary>
              <pre className="overflow-x-auto text-xs">{statement.triples.join("\n")}</pre>
            </details>
          </li>
        ))}
      </ol>
    </section>
  );
}
