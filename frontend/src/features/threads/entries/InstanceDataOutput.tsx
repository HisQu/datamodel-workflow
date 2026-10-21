import { useTranslation } from "react-i18next";
import type { InstanceDataSet } from "../../../api/threads/liveMessages";
import { readableTriple } from "../../../shared/formatting/triples";

/** A step's instance data in the Thread (knowledge-data.md K-9): each statement as readable triples, then its passages. */
export default function InstanceDataOutput({ output }: { output: InstanceDataSet }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-1 text-sm">
      <p>{t("threads.output.instanceData", { count: output.statements.length, document: output.document, model: output.model })}</p>
      <ul className="space-y-1 text-xs">
        {output.statements.map((statement) => (
          <li key={statement.triples.join("\n")}>
            {statement.triples.map((triple) => (
              <span key={triple} className="block font-mono">{readableTriple(triple)}</span>
            ))}
            {statement.evidence.map((span) => (
              <span key={`${span.segment}:${String(span.start)}`} className="app-text-muted block">
                <q>{span.quote}</q> <span className="font-mono text-[10px]">{span.segment}</span>
              </span>
            ))}
            {statement.note === "" ? null : <span className="app-text-muted block">{statement.note}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}
