import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import {
  declineRequest,
  grantRequest,
  listRequestsToDecide,
  type DecidableRequest,
  type RequestOffer,
} from "../../../api/access/accessRequestsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { toUiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import DropdownChevron from "../../../ui/overlays/DropdownChevron";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import MenuButton from "../../../ui/overlays/MenuButton";
import { needText } from "../../../ui/feedback/refusalWords";

interface RequestsToDecideProps {
  /** The project, or `null` for installation permissions (Administration › Accounts). */
  projectId: string | null;
  /** A grant put someone into a group: the list of groups and people reads again. */
  onGranted: () => void;
}

/**
 * The waiting requests one may grant, on top of Project › Access and Administration › Accounts
 * (accounts.md GS-8, redesign R3-3 `access`): who asks for what and why; granting offers the group
 * that adds least first, with what it adds, the broader ones on request; or decline. Nothing
 * shows while none waits.
 */
export default function RequestsToDecide({ projectId, onGranted }: RequestsToDecideProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listRequestsToDecide(projectId, signal), [projectId]);
  const { state, reload, refresh } = useLoad(load);
  if (state.status === "failed") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />;
  if (state.status !== "loaded" || state.value.length === 0) return null;
  return (
    <ul aria-label={t("access.requests.title")} className="space-y-2">
      {state.value.map((decidable) => (
        <RequestRow key={decidable.request.requestId} decidable={decidable} projectId={projectId}
          onDecided={(granted) => { refresh(); if (granted) onGranted(); }} />
      ))}
    </ul>
  );
}

function RequestRow({ decidable, projectId, onDecided }: { decidable: DecidableRequest; projectId: string | null; onDecided: (granted: boolean) => void }) {
  const { t, i18n } = useTranslation();
  const { state, submit } = useSubmission();
  const pending = state.status === "submitting";
  const { request, requesterName, offers } = decidable;
  const [least, ...broader] = offers;
  // What joining a group gives here, beyond the request: "adds Propose changes and Releases".
  const adds = (offer: RequestOffer) => t("access.requests.adds", {
    grants: new Intl.ListFormat(i18n.resolvedLanguage, { type: "conjunction" }).format(
      offer.adds.filter((added) => added.projectId === projectId).map((added) => needText(t, added.needs))),
  });
  const grant = (offer: RequestOffer) => {
    submit(async () => {
      try {
        await grantRequest(request.requestId, offer.groupId);
      } catch (caught) {
        // The person was put in, but the request ended meanwhile (409 with `joined_group`): granted all the same.
        const error = toUiError(caught);
        if (error.kind !== "problem" || typeof error.problem.details["joined_group"] !== "string") throw caught;
      }
      onDecided(true);
    });
  };
  return (
    <li className="app-card flex flex-wrap items-center gap-3 px-4 py-2 text-sm">
      <p className="min-w-0 flex-1">
        <span className="font-semibold">{requesterName}</span>
        {` ${t("access.requests.asks", { permission: needText(t, request.needs) })}`}
        {request.reason === "" ? null : <span className="app-text-muted">{` · ${t("access.requests.reason", { reason: request.reason })}`}</span>}
      </p>
      {least === undefined ? null : (
        <>
          <span className="app-text-muted text-xs">{adds(least)}</span>
          <AppButton variant="primary" size="sm" disabled={pending} onClick={() => { grant(least); }}>{t("access.addTo", { group: least.name })}</AppButton>
        </>
      )}
      {broader.length === 0 ? null : (
        <MenuButton
          align="right"
          width="lg"
          sections={[{ id: "broader", items: broader.map((offer) => ({
            id: offer.groupId,
            label: `${t("access.addTo", { group: offer.name })} · ${adds(offer)}`,
            action: { kind: "select", onSelect: () => { grant(offer); } },
          })) }]}
          renderTrigger={(trigger, open) => (
            <AppButton {...trigger} variant="secondary" size="sm" disabled={pending}>
              {t("access.requests.otherGroups")}
              <DropdownChevron open={open} />
            </AppButton>
          )}
        />
      )}
      <AppButton variant="secondary" size="sm" disabled={pending}
        onClick={() => { submit(async () => { await declineRequest(request.requestId); onDecided(false); }); }}>
        {t("access.requests.decline")}
      </AppButton>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} className="w-full" /> : null}
    </li>
  );
}
