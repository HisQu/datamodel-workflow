import { useContext, type CSSProperties } from "react";
import type { LinkRow } from "./clauseReadings";
import TextFocusButton from "./TextFocusButton";
import { chipClassName, type EvidenceFocus } from "../host";
import { DetailLevelContext } from "../statements/detailLevel";

/** How a card names other statements: each one's "#n kind" and its family's colour, as its mark has them. */
export interface StatementLinking {
  readonly rows: (key: string) => readonly LinkRow[];
  readonly labelOf: (key: string) => string;
  /** A statement's number and kind, which its reference shows apart ("#3 ‹Pfründenbesitz›"); without, its label. */
  readonly refOf?: (key: string) => { readonly number: number; readonly kind: string } | undefined;
  readonly colourOf: (key: string) => string | undefined;
  /** The other texts that name a participant of statement `key` its own text doesn't (Daniel's "genannt in"). */
  readonly namedIn?: (key: string, actor: string) => readonly string[];
}

/**
 * A card's rows that name other statements ("Teil von", "Non-Obstanz", "Beruht auf"), each statement a link that leads to
 * its words and card as its own line does, its chip coloured as its mark (document-view.md, contract of 25 Nov).
 */
export default function StatementLinks({ rows, links, focus }: { rows: readonly LinkRow[]; links: StatementLinking; focus: EvidenceFocus }) {
  // A row's own words show from the details on, as Daniel's clause words do (his level 2).
  const level = useContext(DetailLevelContext);
  if (rows.length === 0) return null;
  return (
    <dl className="grid grid-cols-[fit-content(50%)_minmax(0,1fr)] gap-x-3 gap-y-0.5 text-sm">
      {rows.map((row) => (
        <div key={`${row.label} ${row.lead}`} className="contents">
          <dt className="app-text-muted app-row-key">{row.label}</dt>
          <dd className="flex min-w-0 flex-wrap items-baseline gap-1">
            {row.lead === "" ? null : <span>{row.lead}</span>}
            {row.targets.map((target, index) => (
              <span key={target} className="inline-flex items-baseline">
                <StatementChip statementKey={target} links={links} focus={focus} />
                {row.listed === true && index < row.targets.length - 1 ? "," : null}
              </span>
            ))}
            {row.words === undefined || row.words.length === 0 || level === "essentials" ? null : (
              <blockquote className="app-statement-quote basis-full">{row.words.map((words, index) => <span key={index}>{index === 0 ? null : " "}<q>{words}</q></span>)}</blockquote>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/**
 * One statement as a link: its number, then its kind's chip in its family's colour where the view gives one (Daniel's
 * `st_ref`), else its label in the shared chip. It leads to its words and card as its own line does.
 */
export function StatementChip({ statementKey, links, focus }: { statementKey: string; links: StatementLinking; focus: EvidenceFocus }) {
  const colour = links.colourOf(statementKey), ref = links.refOf?.(statementKey);
  const chip = colour === undefined ? chipClassName() : "app-mark-chip";
  return (
    <span style={colour === undefined ? undefined : ({ "--mark-color": colour } as CSSProperties)}>
      <TextFocusButton statementKey={statementKey} focus={focus} className={ref === undefined ? chip : "whitespace-nowrap rounded"}>
        {ref === undefined ? links.labelOf(statementKey) : <><b className="tabular-nums">#{ref.number}</b> <span className={chip}>{ref.kind}</span></>}
      </TextFocusButton>
    </span>
  );
}
