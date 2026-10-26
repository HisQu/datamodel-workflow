import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { decodeProcessItemContent, type LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import { commitItemEdits } from "../../../api/content/changeSetsApi";
import { getItemVersion, type ItemVersion } from "../../../api/content/itemsApi";
import type { ItemChange, Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import AppButton from "../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { iriLocalName } from "../../../shared/references/shortReferences";
import { brokenLinks, labelListDiff, relinkedDefinition, type BrokenLink, type LabelField } from "./labelListDiff";

function readVersion(reference: string | null, signal: AbortSignal): Promise<ItemVersion | null> {
  return reference === null ? Promise.resolve(null) : getItemVersion(reference, signal);
}

function labelList(version: ItemVersion | null): LabelListContent | null {
  const content = version === null ? null : decodeProcessItemContent("label_list", version.definition);
  return content?.kind === "label_list" ? content.definition : null;
}

/**
 * A changed label list in review (curation-ui.md CU-4), in three blocks. Labels: added,
 * removed and changed, by key. Needs a decision: links to terms the change set removes or
 * renames; re-targeting or dropping one is an edit, committed to the change set on the
 * head shown, and the label list's curator approves the result. Rules: this list is
 * written by hand, so there is no rule set to be in step with.
 */
export default function LabelListUnit({ item, review, canEdit, onChanged }: { item: ItemChange; review: Review; canEdit: boolean; onChanged: () => void }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => Promise.all([readVersion(item.oldReference, signal), readVersion(item.newReference, signal)]), [item.oldReference, item.newReference]);
  const { state, reload } = useLoad(load);
  const versions = state.status === "loaded" ? state.value : null;
  const before = labelList(versions?.[0] ?? null);
  const after = labelList(versions?.[1] ?? null);
  const diff = useMemo(() => labelListDiff(before, after), [before, after]);
  const links = useMemo(() => brokenLinks(after, item.itemId, review.conflictCheck?.findings ?? []), [after, item.itemId, review.conflictCheck]);
  const labels = review.conflictCheck?.termLabels ?? {};
  const termName = (iri: string) => labels[iri] ?? iriLocalName(iri);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("reviews.item.loadingDefinition")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  const stored = versions?.[1]?.definition ?? null;
  return (
    <div className="space-y-4">
      <section className="space-y-2" aria-labelledby="labels-diff">
        <h4 id="labels-diff" className="app-subsection-title text-sm">
          {t("reviews.collaboration.labels.labels")}
        </h4>
        {diff.added.length + diff.removed.length + diff.changed.length === 0 ? <p className="app-text-muted text-sm">{t("reviews.collaboration.labels.noLabelChange")}</p> : null}
        <ul className="space-y-1 text-sm">
          {diff.added.map((label) => (
            <li key={`added:${label.key}`} className="app-diff-existing rounded px-2 py-1">
              <span className="font-medium">{t("reviews.collaboration.labels.added", { name: label.name })}</span> <span className="app-text-muted text-xs">{label.description}</span>
            </li>
          ))}
          {diff.removed.map((label) => (
            <li key={`removed:${label.key}`} className="app-diff-new rounded px-2 py-1">
              <span className="font-medium">{t("reviews.collaboration.labels.removed", { name: label.name })}</span>
            </li>
          ))}
          {diff.changed.map((change) => (
            <li key={`changed:${change.after.key}`} className="app-diff-changed rounded px-2 py-1">
              <p className="font-medium">{t("reviews.collaboration.labels.changed", { name: change.after.name })}</p>
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 text-xs">
                {change.fields.map((field) => (
                  <div key={field} className="contents">
                    <dt className="app-text-muted">{t(`reviews.collaboration.labels.fields.${field}`)}</dt>
                    <dd>
                      <span className="line-through opacity-75">{show(change.before[field], field, termName)}</span> <span className="font-medium">{show(change.after[field], field, termName)}</span>
                    </dd>
                  </div>
                ))}
              </dl>
            </li>
          ))}
        </ul>
        {diff.unchangedCount > 0 ? <p className="app-text-muted text-xs">{t("reviews.collaboration.labels.unchanged", { count: diff.unchangedCount })}</p> : null}
      </section>
      <section className="space-y-2" aria-labelledby="labels-decide">
        <h4 id="labels-decide" className="app-subsection-title text-sm">
          {t("reviews.collaboration.labels.decide")}
        </h4>
        {links.length === 0 ? <p className="app-text-muted text-sm">{t("reviews.collaboration.labels.nothingToDecide")}</p> : null}
        <ul className="space-y-2">
          {links.map((link) => (
            <BrokenLinkRow
              key={`${link.labelKey}:${link.term}`}
              link={link}
              termName={termName}
              canEdit={canEdit && stored !== null && item.newReference !== null}
              commit={async (replacement) => {
                const basedOn = item.newReference === null ? null : parseDocumentVersionRef(item.newReference)?.version ?? null;
                if (stored === null || basedOn === null) {
                  return;
                }
                // The definition as stored, so fields the decoder leaves out (its lifecycle) stay.
                const content = relinkedDefinition(stored as unknown as LabelListContent, link, replacement);
                await commitItemEdits(review.changeSet.changeSetId, review.head, [{ operation: "replace", item_id: item.itemId, content, based_on: basedOn }]);
                onChanged();
              }}
            />
          ))}
        </ul>
      </section>
      <section className="space-y-1" aria-labelledby="labels-rules">
        <h4 id="labels-rules" className="app-subsection-title text-sm">
          {t("reviews.collaboration.labels.rules")}
        </h4>
        <p className="app-text-muted text-sm">{t("reviews.collaboration.labels.byHand")}</p>
      </section>
    </div>
  );
}

/** A field's value in words; linked terms by their labels, everything else as written. */
function show(value: string | readonly string[], field: LabelField, termName: (iri: string) => string): string {
  if (typeof value === "string") {
    return value === "" ? "—" : value;
  }
  return value.length === 0 ? "—" : value.map((entry) => (field === "ontology_terms" ? termName(entry) : entry)).join(", ");
}

function BrokenLinkRow({ link, termName, canEdit, commit }: { link: BrokenLink; termName: (iri: string) => string; canEdit: boolean; commit: (replacement: string | null) => Promise<void> }) {
  const { t } = useTranslation();
  const editing = useSubmission();
  const run = (replacement: string | null) => {
    editing.submit(() => commit(replacement));
  };
  return (
    <li className="app-card space-y-1 p-2 text-sm">
      <p>
        {link.renamedTo === null
          ? t("reviews.collaboration.labels.linkRemoved", { label: link.labelName, term: termName(link.term) })
          : t("reviews.collaboration.labels.linkRenamed", { label: link.labelName, term: termName(link.term), renamedTo: termName(link.renamedTo) })}
      </p>
      {canEdit ? (
        <div className="flex flex-wrap gap-2">
          {link.renamedTo !== null ? (
            <AppButton
              size="xs"
              disabled={editing.state.status === "submitting"}
              onClick={() => {
                run(link.renamedTo);
              }}
            >
              {t("reviews.collaboration.labels.retarget", { term: termName(link.renamedTo) })}
            </AppButton>
          ) : null}
          <AppButton
            size="xs"
            variant="ghost"
            disabled={editing.state.status === "submitting"}
            onClick={() => {
              run(null);
            }}
          >
            {t("reviews.collaboration.labels.dropLink")}
          </AppButton>
        </div>
      ) : null}
      {editing.state.status === "failed" ? <ErrorNotice error={editing.state.error} compact={true} /> : null}
    </li>
  );
}
