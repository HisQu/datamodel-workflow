import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import { useDataModel } from "../../ontology/page/dataModelContext";
import ExtractionList from "./ExtractionList";
import { INSTANCE_STATE_FILTERS, instanceStateOfSearch } from "./instanceStates";

/**
 * The Data model page's Instances tab (F11): the project's extraction results, which come
 * from Thread outputs and wait for a curator, by curation state, proposed first. Accepted
 * results are released with "Release…" in the page's header (K-12, F2); the first release
 * creates the release series.
 */
export default function InstancesTab() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { search } = useLocation();
  const { projectId } = useDataModel();
  const state = instanceStateOfSearch(search);
  return (
    <section className="mx-auto max-w-5xl space-y-3" aria-labelledby="extractions">
      <h3 id="extractions" className="app-title text-base font-semibold">{t("data.index.extractions")}</h3>
      <p className="app-text-muted text-sm">{t("data.index.intro")}</p>
      <SegmentedControl
        label={t("data.index.extractions")}
        options={INSTANCE_STATE_FILTERS.map((candidate) => ({ key: candidate, label: candidate === "all" ? t("data.index.all") : t(`data.states.${candidate}`) }))}
        selected={state}
        onSelect={(candidate) => { void navigate(appPaths.instances(candidate), { replace: true }); }}
        size="regular"
      />
      <ExtractionList projectId={projectId} state={state === "all" ? null : state} />
    </section>
  );
}
