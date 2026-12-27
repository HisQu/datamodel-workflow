import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listOpenInvitations, revokeInvitation, type ListedInvitation } from "../../../api/invitationsApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import type { GroupNamer } from "../model/groupNames";
import { joinedGroups } from "./joinedGroups";

interface OpenInvitationsProps {
  projectId: string;
  namer: GroupNamer;
  /** How many invitations were sent from this page: a new one reads the list again. */
  sent: number;
}

/**
 * Project › Access, for whoever manages its people (accounts.md GS-7): the invitations still open
 * into this project, newest first, each with the groups it joins, who sent it and until when it
 * holds. One is revoked after asking, since its link can't be brought back; one the reader may not
 * revoke, as the server says, says who can. Nothing shows while none is open. The question stands
 * apart from the list, so a refusal stays readable while the list is read again.
 */
export default function OpenInvitations({ projectId, namer, sent }: OpenInvitationsProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listOpenInvitations(projectId, signal), [projectId]);
  const { state, reload, refresh } = useLoad(load);
  const [shownSent, setShownSent] = useState(sent);
  if (shownSent !== sent) {
    setShownSent(sent);
    refresh();
  }
  const [revoking, setRevoking] = useState<ListedInvitation | null>(null);

  return (
    <>
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />
      ) : state.value.length === 0 ? null : (
        <Section title={t("access.openInvitations.title")}>
          <ul className="app-divide-y text-sm">
            {state.value.map((invitation) => (
              <OpenInvitationRow
                key={invitation.invitationId}
                invitation={invitation}
                namer={namer}
                onRevoke={() => {
                  setRevoking(invitation);
                }}
              />
            ))}
          </ul>
        </Section>
      )}
      {revoking === null ? null : (
        <ConfirmAction
          title={t("access.openInvitations.revokeTitle", { email: revoking.email })}
          confirmLabel={t("administration.invitations.revoke")}
          tone="danger"
          onConfirm={async () => {
            try {
              await revokeInvitation(revoking.invitationId);
            } finally {
              // Refused, it may have been accepted or have expired meanwhile: show what is open now.
              refresh();
            }
          }}
          onClose={() => {
            setRevoking(null);
          }}
        >
          <p>{t("access.openInvitations.revokeExplained")}</p>
        </ConfirmAction>
      )}
    </>
  );
}

function OpenInvitationRow({
  invitation,
  namer,
  onRevoke,
}: {
  invitation: ListedInvitation;
  namer: GroupNamer;
  onRevoke: () => void;
}) {
  const { t, i18n } = useTranslation();
  const carried = invitation.groupIds.map((groupId) => namer.name(groupId));
  const groups = joinedGroups(t, invitation, carried.length === 0 ? invitation.groupNames : carried);
  const lines = [
    groups.length === 0 ? null : t("administration.invitations.joins", { groups: groups.join(", ") }),
    invitation.invitedBy === "" ? null : t("administration.invitations.by", { name: invitation.invitedBy }),
    t("administration.invitations.until", { time: formatDateTime(invitation.expiresAt, i18n.language) }),
  ].filter((line) => line !== null);
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-2">
      <div className="min-w-0 space-y-0.5">
        <p className="font-semibold break-all">{invitation.email}</p>
        <p className="app-text-muted text-xs">{lines.join(" · ")}</p>
      </div>
      <AppButton
        variant="secondary"
        size="sm"
        unavailable={invitation.revocable ? undefined : t("access.openInvitations.needsAccounts")}
        onClick={onRevoke}
      >
        {t("administration.invitations.revoke")}
      </AppButton>
    </li>
  );
}
