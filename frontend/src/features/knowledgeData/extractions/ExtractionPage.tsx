import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";
import { getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { AnnotationSet } from "../../../api/threads/liveMessages";
import { appPaths } from "../../../shared/routing/appPaths";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import CopyReference from "../../../ui/content/CopyReference";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import AnnotationSetView from "../../annotation/AnnotationSetView";
import DocumentVersionName from "../../sources/document/DocumentVersionName";
import ABoxView from "../abox/ABoxView";
import ProvenancePanel from "../provenance/ProvenancePanel";
import ResearchSpaceLink from "../ResearchSpaceLink";
import CurationActions from "./CurationActions";
import CurationStateBadge from "./CurationStateBadge";
import LineageNotice from "./LineageNotice";

/**
 * `/data-model/instances/<thread>/<entry>`: one extraction result at its deep-link address
 * (F84 H-21), the address every lens opens beside. Instance data shows in its one view,
 * `ABoxView`; annotations in the one span view the Threads use, with the result's
 * provenance. The header links its document and its Thread.
 */
export default function ExtractionPage() {
  const { threadId = "", entry = "" } = useParams();
  const [search] = useSearchParams();
  const revision = search.get("revision");
  const source = `${threadId}#${entry}${revision === null ? "" : `/r${revision}`}`;
  const load = useCallback((signal: AbortSignal) => getExtraction(source, signal), [source]);
  const { state, reload } = useLoad(load);
  const [decided, setDecided] = useState<Extraction | null>(null);
  const { t } = useTranslation();

  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} loadingClassName="py-10" onRetry={reload} />;
  const extraction = decided?.source === source ? decided : state.value;
  return (
    <div className="mx-auto max-w-6xl space-y-4 py-4">
      <ExtractionHeader extraction={extraction} />
      <LineageNotice extraction={extraction} />
      {extraction.instanceStatements.length > 0 ? (
        <ABoxView key={extraction.source} extraction={extraction} />
      ) : (
        <section className="app-card space-y-3 p-3" aria-label={t("data.extraction.title")}>
          <AnnotationSetView output={annotationSetOf(extraction)} />
          <h3 className="app-title text-base font-semibold">{t("data.provenance.title")}</h3>
          <ProvenancePanel extraction={extraction} />
        </section>
      )}
      <CurationActions extraction={extraction} onDecided={setDecided} />
    </div>
  );
}

/** An annotation result as the span view draws it, the Thread's own form (W-6). */
function annotationSetOf(extraction: Extraction): AnnotationSet {
  return {
    output_kind: "annotations",
    document: extraction.document,
    label_list: extraction.labelList ?? "",
    annotations: extraction.statements.map(({ segment, start, end, quote, label, note }) => ({ segment, start, end, quote, label, note })),
  };
}

function ExtractionHeader({ extraction }: { extraction: Extraction }) {
  const { t, i18n } = useTranslation();
  return (
    <header className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="app-title text-xl font-bold">{t("data.extraction.title")}</h2>
        <CurationStateBadge state={extraction.state} />
        <CopyReference value={extraction.iri} label={t("data.extraction.copyIri")} />
        <ResearchSpaceLink iri={extraction.iri} />
      </div>
      <p className="app-text-muted flex flex-wrap gap-x-3 text-sm">
        <DocumentVersionName reference={extraction.document} />
        <span>
          {t("data.extraction.generatedWhen", {
            generation: t(`data.generation.${extraction.generation.kind}`),
            time: formatTimeAgo(extraction.recordedAt, i18n.resolvedLanguage),
          })}
        </span>
        <Link to={appPaths.thread(extraction.threadId, extraction.outputEntry)} className="app-link">
          {t("data.extraction.openThread")}
        </Link>
      </p>
    </header>
  );
}
