import { XMarkIcon } from "@heroicons/react/20/solid";
import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { AccessList } from "../../../api/access/accessModel";
import type { Decision } from "../../../api/access/decisions";
import { listItemCurators, type ItemCurator } from "../../../api/access/itemCuratorsApi";
import { listCorpora, type CorpusSummary } from "../../../api/content/corporaApi";
import { getItemVersionById } from "../../../api/content/itemsApi";
import { itemIdOf } from "../../../api/content/processDefinitions";
import { ITEM_KINDS } from "../../../api/content/reviewDecoders";
import { isProblemWithCode, toUiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { LibraryPicker } from "../../search";
import { itemKindText } from "../../workflows";
import { itemCuratorMade, itemCuratorTakenBack } from "../changes/accessChanges";
import type { AccessChanges } from "../changes/useAccessChanges";

interface PersonItemsProps {
  projectId: string;
  /** The project's list; a newer one means the person's items may have changed. */
  list: AccessList;
  person: { readonly userId: string; readonly name: string };
  /** Whether the server would make this person the curator of an item here. */
  eligible: boolean;
  /** The server's decision on managing curators here: refused, each change says what it needs. */
  managingCurators: Decision;
  changes: AccessChanges;
}

/**
 * The items a person curates one by one, beside what their groups let them curate (accounts.md,
 * item curators). Whoever may manage curators makes them the curator of one more item of the
 * project's library, or takes one back; each change applies at once, with Undo.
 */
export default function PersonItems({
  projectId,
  list,
  person,
  eligible,
  managingCurators,
  changes,
}: PersonItemsProps) {
  const { t } = useTranslation();
  const curates = list.people.some((listed) => listed.userId === person.userId && listed.itemCurations.length > 0);
  const kinds = useMemo(() => ITEM_KINDS.filter((kind) => list.itemKinds.includes(kind)), [list.itemKinds]);
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between gap-2">
        <h4 className="app-label text-xs">{t("access.items.title")}</h4>
        <LibraryPicker
          projectId={projectId}
          kinds={kinds}
          buttonLabel={t("access.items.add")}
          searchLabel={t("access.items.find")}
          align="right"
          disabled={changes.busy}
          requires={managingCurators}
          unavailable={eligible ? undefined : t("access.items.needsView", { name: person.name })}
          onPick={(item) => {
            const picked = { itemKind: item.kind, itemId: itemIdOf(item.reference), name: item.name };
            changes.run(itemCuratorMade(t, projectId, picked, person));
          }}
        />
      </div>
      {curates ? (
        <CuratedItems
          projectId={projectId}
          list={list}
          person={person}
          eligible={eligible}
          managingCurators={managingCurators}
          changes={changes}
        />
      ) : (
        <p className="app-text-muted text-sm">{t("access.items.none")}</p>
      )}
    </div>
  );
}

function CuratedItems({ projectId, list, person, eligible, managingCurators, changes }: PersonItemsProps) {
  const { t } = useTranslation();
  const load = useCallback(
    async (signal: AbortSignal) => {
      const curators = await listItemCurators(projectId, signal);
      const own = curators.filter((curator) => curator.userId === person.userId);
      const corpora = own.some((curator) => curator.itemKind === "corpus") ? await listCorpora(projectId, signal) : [];
      return Promise.all(
        own.map(async (curator) => ({ curator, found: await foundItem(projectId, curator, corpora, signal) })),
      );
    },
    [projectId, person.userId],
  );
  const { state, reload, refresh } = useLoad(load);
  const [shownList, setShownList] = useState(list);
  if (shownList !== list) {
    setShownList(list);
    refresh();
  }
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />;
  return (
    <ul className="space-y-1 text-sm">
      {state.value.map(({ curator, found }) => {
        const kind = itemKindText(curator.itemKind, t);
        const name = found.as === "named" ? found.name : found.as === "itsKind" ? kind : t("access.items.gone");
        const item = { ...curator, name };
        return (
          <li key={curator.assignmentId} className="flex items-center gap-2">
            <span className="min-w-0 [overflow-wrap:anywhere]">{item.name}</span>
            {found.as === "itsKind" ? null : <Chip size="compact">{kind}</Chip>}
            <AppButton
              variant="ghost"
              size="sm"
              aria-label={t("access.items.takeBack", { item: item.name, name: person.name })}
              disabled={changes.busy}
              requires={managingCurators}
              onClick={() => {
                changes.run(itemCuratorTakenBack(t, projectId, item, person, eligible));
              }}
            >
              <XMarkIcon className="h-4 w-4" aria-hidden="true" />
            </AppButton>
          </li>
        );
      })}
    </ul>
  );
}

/** What an assignment names: an item or corpus by its name, or what the project has only one of, such
 * as its knowledge data, by its kind; `gone` once the project no longer holds it. */
type FoundItem = { readonly as: "named"; readonly name: string } | { readonly as: "itsKind" } | { readonly as: "gone" };

async function foundItem(
  projectId: string,
  curator: ItemCurator,
  corpora: readonly CorpusSummary[],
  signal: AbortSignal,
): Promise<FoundItem> {
  if (curator.itemKind === "corpus") {
    const corpus = corpora.find((listed) => listed.corpusId === curator.itemId);
    return corpus === undefined ? { as: "gone" } : { as: "named", name: corpus.name };
  }
  if (!ITEM_KINDS.some((kind) => kind === curator.itemKind)) return { as: "itsKind" };
  try {
    return { as: "named", name: (await getItemVersionById(projectId, curator.itemId, null, signal)).name };
  } catch (error) {
    if (isProblemWithCode(toUiError(error), "resource_not_found")) return { as: "gone" };
    throw error;
  }
}
