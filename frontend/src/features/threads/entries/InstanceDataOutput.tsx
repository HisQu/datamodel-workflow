import { Trans } from "react-i18next";
import { Link } from "react-router";
import type { InstanceDataSet } from "../../../api/threads/liveMessages";
import { readableTriple } from "../../../shared/formatting/triples";
import { parseCollectionVersionRef, parseContentAddress } from "../../../shared/references/contentReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import DocumentVersionName from "../../sources/document/DocumentVersionName";
import { segmentDisplayName } from "../../sources/document/documentNames";

/** A step's instance data in the Thread (knowledge-data.md K-9): each statement as readable triples, then its passages. */
export default function InstanceDataOutput({ output }: { output: InstanceDataSet }) {
  return (
    <div className="space-y-1 text-sm">
      <p>
        <Trans
          i18nKey="threads.output.instanceData"
          count={output.statements.length}
          components={{ document: <DocumentVersionName reference={output.document} />, model: <ModelVersionName reference={output.model} /> }}
        />
      </p>
      <ul className="space-y-1 text-xs">
        {output.statements.map((statement) => (
          <li key={statement.triples.join("\n")}>
            {statement.triples.map((triple) => (
              <span key={triple} className="block font-mono">{readableTriple(triple)}</span>
            ))}
            {statement.evidence.map((span) => (
              <span key={`${span.segment}:${String(span.start)}`} className="app-text-muted block">
                <q>{span.quote}</q> <EvidenceSegment segment={span.segment} />
              </span>
            ))}
            {statement.note === "" ? null : <span className="app-text-muted block">{statement.note}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** The segment a quote is from, by its readable name, linking to it in the document version. */
function EvidenceSegment({ segment }: { segment: string }) {
  const address = parseContentAddress(segment);
  const version = address?.document.version ?? null;
  if (address === null || version === null || address.segmentPath === null) {
    return <span className="break-all font-mono text-[10px]">{segment}</span>;
  }
  return (
    <Link to={appPaths.sourceDocument({ documentId: address.document.documentId, version }, address.segmentPath)} title={segment} className="app-link">
      {segmentDisplayName(address.segmentPath)}
    </Link>
  );
}

/** The model version by its short commit, opening the ontology at that version. */
function ModelVersionName({ reference }: { reference: string }) {
  const version = parseCollectionVersionRef(reference);
  if (version === null) {
    return <span className="break-all font-mono">{reference}</span>;
  }
  return (
    <Link to={appPaths.ontology({ version: version.commit })} title={reference} className="app-link font-mono underline">
      @{version.commit.slice(0, 6)}
    </Link>
  );
}
