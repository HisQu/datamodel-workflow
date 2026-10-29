import { Fragment } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { useMemberNames } from "../../threads/data/useMemberNames";
import { resultProvenance, type ProvenanceLink, type ProvenanceRow, type ProvenanceRowKey } from "./resultProvenance";
import { processTerm } from "../../../api/content/processTerms";
import { classText } from "../../workflows/inputCards/typeWords";

const MONOSPACED_ROWS: ReadonlySet<ProvenanceRowKey> = new Set(["contentVersion", "corpusVersion", "inputDigest"]);

/**
 * The provenance of an extraction result: the Thread entry that holds it, the versions,
 * model and people of the step that produced it, and the curators who decided it
 * (FR-DATA-3). Each statement's exact source is drawn on the text beside it.
 */
export default function ProvenancePanel({ extraction }: { extraction: Extraction }) {
  const { t } = useTranslation();
  const people = useMemberNames(extraction.projectId);
  const rows = resultProvenance(extraction);
  const shown = (row: ProvenanceRow): string => {
    if (row.link?.kind === "person") {
      const name = people.nameOf(row.link.userId);
      return row.key === "curator" ? `${name}, ${t(`data.curation.kinds.${row.value}`)}` : name;
    }
    return row.key === "generatedBy" ? t(`data.generation.${row.value}`) : row.value;
  };

  return (
    <section className="space-y-2" aria-label={t("data.provenance.title")}>
      <dl className="grid grid-cols-[minmax(7rem,9rem)_1fr] gap-x-3 gap-y-1 text-sm">
        {rows.map((row, index) => (
          <Fragment key={`${row.key}-${String(index)}`}>
            <dt className="app-text-muted">{row.key === "contentVersion" ? classText(processTerm("ContentVersion"), t) : t(`data.provenance.rows.${row.key}`)}</dt>
            <dd className="min-w-0 break-all">
              {row.link === null || row.link.kind === "person" ? (
                <span className={MONOSPACED_ROWS.has(row.key) ? "font-mono text-xs" : ""}>{shown(row)}</span>
              ) : (
                <Link to={linkPath(row.link)} className="app-link font-mono text-xs">
                  {row.value}
                </Link>
              )}
            </dd>
          </Fragment>
        ))}
      </dl>
      <p className="app-text-muted text-xs">{t("data.provenance.recordedOnly")}</p>
    </section>
  );
}

function linkPath(link: Exclude<ProvenanceLink, { kind: "person" }>): string {
  switch (link.kind) {
    case "threadEntry":
      return appPaths.thread(link.threadId, link.entry);
    case "item":
      return appPaths.item(link.reference);
  }
}
