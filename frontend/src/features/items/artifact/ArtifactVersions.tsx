import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ItemVersionOrigin } from "../../../api/content/authoring/itemUsageApi";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { lineDiff } from "../../../shared/text/lineDiff";
import AppButton from "../../../ui/buttons/AppButton";
import TextDiff from "../../../ui/content/TextDiff";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import FieldChangeList from "../../reviews/diff/FieldChangeList";
import { fieldDiff } from "../../reviews/diff/fieldDiff";
import { shortReference } from "../../../shared/references/shortReferences";
import MadeByText from "./MadeByText";
import { CONTROL_ROW_TEXT_CLASS } from "../../processAuthoring/shared/authoringStyles";

/** Every version `main` held, newest first, each with who or what made it and its diff to the one before (AU-5). */
export default function ArtifactVersions({ versions, shown }: { versions: readonly ItemVersionOrigin[]; shown: string }) {
  const { t } = useTranslation();
  return (
    <section className="app-card space-y-2 p-3">
      <h3 className="app-title text-base font-semibold">{t("authoring.artifactPage.versions")}</h3>
      {versions.length === 0 ? <p className="app-text-muted text-sm">{t("authoring.artifactPage.noVersions")}</p> : null}
      <ol className="space-y-2">
        {versions.map((version, index) => (
          <VersionEntry key={version.reference} version={version} number={versions.length - index} previous={versions[index + 1]?.reference ?? null} shown={version.reference === shown} />
        ))}
      </ol>
    </section>
  );
}

function VersionEntry({ version, number, previous, shown }: { version: ItemVersionOrigin; number: number; previous: string | null; shown: boolean }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return (
    <li className="space-y-1 border-l-2 pl-3">
      <p className={CONTROL_ROW_TEXT_CLASS}>
        <span className="font-semibold">{t("authoring.artifactPage.version", { number })}</span>
        <Link to={appPaths.item(version.reference)} className="app-link font-mono text-xs underline" aria-current={shown ? "page" : undefined}>
          @{shortReference("version", version.reference)}
        </Link>
        {shown ? <span className="app-chip px-1.5 py-0 text-xs">{t("authoring.artifactPage.shown")}</span> : null}
        {previous === null ? null : (
          <AppButton variant="ghost" size="xs" aria-expanded={open} onClick={() => { setOpen(!open); }}>
            {open ? t("authoring.artifactPage.hideDiff") : t("authoring.artifactPage.showDiff")}
          </AppButton>
        )}
      </p>
      <MadeByText madeBy={version.madeBy} />
      {open && previous !== null ? <VersionDiff before={previous} after={version.reference} /> : null}
    </li>
  );
}

/** JSON content field by field; Markdown line by line. */
function VersionDiff({ before, after }: { before: string; after: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => Promise.all([readAuthoredItem(before, signal), readAuthoredItem(after, signal)]), [before, after]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  const [old, next] = state.value;
  const oldContent = old.content?.kind === "artifact" ? old.content.definition.content : null;
  const newContent = next.content?.kind === "artifact" ? next.content.definition.content : null;
  if (typeof oldContent === "string" && typeof newContent === "string") {
    return <TextDiff label={t("authoring.artifactPage.diffLabel")} lines={lineDiff(oldContent, newContent)} />;
  }
  return <FieldChangeList changes={fieldDiff(oldContent, newContent)} />;
}
