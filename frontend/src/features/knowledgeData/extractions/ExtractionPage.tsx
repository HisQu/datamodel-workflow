import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";
import { getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import CopyReference from "../../../ui/content/CopyReference";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { classNames } from "../../../ui/styles/classNames";
import ResearchSpaceLink from "../ResearchSpaceLink";
import ProvenancePanel from "../provenance/ProvenancePanel";
import LineageNotice from "./LineageNotice";
import CurationActions from "./CurationActions";
import CurationStateBadge from "./CurationStateBadge";
import ABoxView from "../abox/ABoxView";
import Chip from "../../../ui/feedback/Chip";

/**
 * `/data/extractions/<thread>/<entry>`: one extraction result. Its statements are listed
 * with their quotes and labels; picking one shows its provenance beside it. A curator of
 * the label list accepts or rejects the result.
 */
export default function ExtractionPage() {
  const { t } = useTranslation();
  const { threadId = "", entry = "" } = useParams();
  const [search] = useSearchParams();
  const revision = search.get("revision");
  const source = `${threadId}#${entry}${revision === null ? "" : `/r${revision}`}`;
  const load = useCallback((signal: AbortSignal) => getExtraction(source, signal), [source]);
  const { state, reload } = useLoad(load);
  const [decided, setDecided] = useState<Extraction | null>(null);
  const [picked, setPicked] = useState(1);

  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} className="py-10" />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  const extraction = decided?.source === source ? decided : state.value;
  const statement = extraction.statements.find((candidate) => candidate.number === picked) ?? extraction.statements[0];
  if (extraction.instanceStatements.length > 0) {
    return (
      <div className="mx-auto max-w-6xl space-y-4 py-4">
        <ExtractionHeader extraction={extraction} />
        <LineageNotice extraction={extraction} />
        <ABoxView key={extraction.source} extraction={extraction} />
        <CurationActions extraction={extraction} onDecided={setDecided} />
      </div>
    );
  }
  return (
    <div className="mx-auto max-w-6xl space-y-4 py-4">
      <ExtractionHeader extraction={extraction} />
      <LineageNotice extraction={extraction} />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <section className="app-card space-y-2 p-3" aria-labelledby="statements">
          <h3 id="statements" className="app-title text-base font-semibold">
            {t("data.extraction.statements", { count: extraction.statements.length })}
          </h3>
          <p className="app-text-muted text-xs">{t("data.extraction.pickStatement")}</p>
          <ul className="space-y-1">
            {extraction.statements.map((candidate) => (
              <li key={candidate.number}>
                <button
                  type="button"
                  aria-pressed={candidate.number === statement?.number}
                  className={classNames(
                    "app-surface w-full rounded border p-2 text-left text-sm",
                    candidate.number === statement?.number ? "app-nav-item-active" : "",
                  )}
                  onClick={() => {
                    setPicked(candidate.number);
                  }}
                >
                  <span className="font-semibold">“{candidate.quote}”</span>{" "}
                  <Chip tone="info">{candidate.label}</Chip>
                  <span className="app-text-muted block font-mono text-xs">{candidate.segment.split("#")[1]}, {candidate.start}–{candidate.end}</span>
                  {candidate.note !== "" ? <span className="app-text-muted block text-xs">{candidate.note}</span> : null}
                </button>
              </li>
            ))}
          </ul>
        </section>
        {statement === undefined ? null : <ProvenancePanel extraction={extraction} statement={statement} />}
      </div>
      <CurationActions extraction={extraction} onDecided={setDecided} />
    </div>
  );
}

function ExtractionHeader({ extraction }: { extraction: Extraction }) {
  const { t, i18n } = useTranslation();
  return (
    <header className="space-y-1">
      <Link to={appPaths.data()} className="app-link text-sm">← {t("sections.data")}</Link>
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="app-title text-xl font-bold">{t("data.extraction.title")}</h2>
        <CurationStateBadge state={extraction.state} />
        <CopyReference value={extraction.iri} label={t("data.extraction.copyIri")} />
        <ResearchSpaceLink iri={extraction.iri} />
      </div>
      <p className="app-text-muted flex flex-wrap gap-x-3 text-sm">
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
