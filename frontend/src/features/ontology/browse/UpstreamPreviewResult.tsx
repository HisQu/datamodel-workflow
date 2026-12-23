import { useTranslation } from "react-i18next";
import type { UpstreamPreview } from "../../../api/content/upstreamPreviewApi";
import { iriLocalName } from "../../../shared/references/shortReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import Chip from "../../../ui/feedback/Chip";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { DocumentViewTerms, labelIn, ModuleReleases } from "../../reviews";
import { itemKindText } from "../../workflows";

/**
 * What importing the version would do, read before anyone starts the import (#289; 18 Dec: an import's merge failed on
 * the document view only after its costly checks had passed): each module's release before and after, the terms it
 * removes, the items that still name one (to revise with the import), and what its merge would refuse in the document
 * view (#283). Nothing is proposed; the import's review then lists every item a changed term touches.
 */
export default function UpstreamPreviewResult({ preview }: { readonly preview: UpstreamPreview }) {
  const { t, i18n } = useTranslation();
  if (preview.current) return <p className="app-text-muted text-xs">{t("ontologyViewer.upstream.preview.current")}</p>;
  const language = i18n.resolvedLanguage ?? "en";
  const names = Object.fromEntries(
    preview.termChanges.flatMap((change) => {
      const label = labelIn(change.labels, language);
      return label === undefined ? [] : [[change.iri, label] as const];
    }),
  );
  const name = (iri: string) => names[iri] ?? iriLocalName(iri);
  const removed = preview.termChanges
    .filter((change) => change.kinds.includes("removed"))
    .map((change) => name(change.iri));
  const renamed = new Map(
    preview.broken.flatMap((broken) =>
      broken.terms.flatMap((term, index) => {
        const to = broken.renamedTo[index];
        return to === null || to === undefined ? [] : [[term, to] as const];
      }),
    ),
  );
  const breaks = preview.broken.length > 0 || preview.documentView.length > 0;
  return (
    <StatusMessage
      tone={breaks ? "warning" : "info"}
      title={t("ontologyViewer.upstream.preview.title")}
      className="max-w-prose space-y-1 text-xs"
    >
      <ModuleReleases updates={preview.moduleUpdates} />
      {removed.length === 0 ? null : (
        <p className="[overflow-wrap:anywhere]">
          {t("ontologyViewer.upstream.preview.removes", { terms: removed.join(", ") })}
        </p>
      )}
      {preview.broken.length === 0 ? null : (
        <>
          <p>{t("ontologyViewer.upstream.preview.broken")}</p>
          <ul className="list-disc pl-5">
            {preview.broken.map((broken) => (
              <li key={broken.item.itemId} className="[overflow-wrap:anywhere]">
                <Chip className="mr-1.5">{itemKindText(broken.item.kind, t)}</Chip>
                <WorkspaceLink route={appPaths.item(broken.item.reference)} className="app-link underline">
                  {broken.item.name}
                </WorkspaceLink>
                {": "}
                {broken.terms
                  .map((term) =>
                    renamed.has(term)
                      ? t("ontologyViewer.upstream.preview.renamedTerm", {
                          term: name(term),
                          to: name(renamed.get(term) ?? term),
                        })
                      : name(term),
                  )
                  .join(", ")}
              </li>
            ))}
          </ul>
        </>
      )}
      {preview.documentView.length === 0 ? null : (
        <>
          <p>{t("ontologyViewer.upstream.preview.documentView")}</p>
          <DocumentViewTerms blocks={preview.documentView} names={names} renamed={renamed} />
        </>
      )}
      {breaks ? (
        <p className="app-text-muted">{t("ontologyViewer.upstream.preview.revise")}</p>
      ) : (
        <p>{t("ontologyViewer.upstream.preview.nothingBreaks")}</p>
      )}
      {preview.otherUses === 0 ? null : (
        <p className="app-text-muted">{t("ontologyViewer.upstream.preview.otherUses", { count: preview.otherUses })}</p>
      )}
    </StatusMessage>
  );
}
