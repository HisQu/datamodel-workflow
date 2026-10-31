import { useTranslation } from "react-i18next";
import { revokeInvitation, type InvitationOffer } from "../../../api/invitationsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Section from "../../../ui/forms/Section";
import { offerLine } from "./offerWords";

/**
 * Invitations nobody accepted yet, as GitHub's pending invitations: for whom, what each gives
 * and until when, and revoking one (F133).
 */
export default function PendingInvitations({ invitations, onRevoked }: { invitations: readonly InvitationOffer[]; onRevoked: () => void }) {
  const { t } = useTranslation();
  return (
    <Section title={t("administration.invitations.title")}>
      <ul className="app-divide-y text-sm">
        {invitations.map((invitation) => <InvitationRow key={invitation.invitationId} invitation={invitation} onRevoked={onRevoked} />)}
      </ul>
    </Section>
  );
}

function InvitationRow({ invitation, onRevoked }: { invitation: InvitationOffer; onRevoked: () => void }) {
  const { t, i18n } = useTranslation();
  const { state, submit } = useSubmission();
  return (
    <li className="space-y-1 py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 space-y-0.5">
          <p className="truncate font-semibold">{invitation.email}</p>
          <p className="app-text-muted text-xs">{offerLine(t, invitation)}</p>
          <p className="app-text-muted text-xs">
            {t("administration.invitations.expires", { time: formatDateTime(invitation.expiresAt, i18n.language) })}
            {invitation.approvesAccount ? "" : ` · ${t("administration.invitations.needsApproval")}`}
          </p>
        </div>
        <AppButton size="sm" variant="secondary" disabled={state.status === "submitting"}
          onClick={() => { submit(async () => { await revokeInvitation(invitation.invitationId); onRevoked(); }); }}>
          {t("administration.invitations.revoke")}
        </AppButton>
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </li>
  );
}
