import { useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { offerFork, offerHostRole, withdrawHostOffer } from "../../../api/threads/threadHostingApi";
import type { HostOffer } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import type { MemberCandidate } from "../composer/mentions";
import { useThreadContext } from "../page/threadPageContext";

interface HandOffDialogProps {
  members: readonly MemberCandidate[];
  lastEntryNumber: number;
  onClose: () => void;
}

type HandOffKind = "hostRole" | "fork";

/**
 * Hand-off, both ways (FR-THREAD-6, T-9): pass the host role to a participant, who accepts
 * with their own connector, or offer them a fork at the latest entry.
 */
export default function HandOffDialog({ members, lastEntryNumber, onClose }: HandOffDialogProps) {
  const { t, i18n } = useTranslation();
  const { threadId, currentUserId } = useThreadContext();
  const candidates = members.filter((member) => member.userId !== currentUserId);
  const [recipient, setRecipient] = useState(candidates[0]?.userId ?? "");
  const [kind, setKind] = useState<HandOffKind>("hostRole");
  const [offer, setOffer] = useState<HostOffer | null>(null);
  const [forkOffered, setForkOffered] = useState(false);
  const { state, submit } = useSubmission();
  const busy = state.status === "submitting";

  const send = () => {
    submit(async () => {
      if (kind === "hostRole") {
        setOffer(await offerHostRole(threadId, recipient));
      } else {
        await offerFork(threadId, recipient, lastEntryNumber);
        setForkOffered(true);
      }
    });
  };

  const withdraw = (current: HostOffer) => {
    submit(async () => {
      setOffer(await withdrawHostOffer(current.offerId));
    });
  };

  const offerLink = offer === null ? null : new URL(appPaths.threadHostOffer(threadId, offer.offerId), window.location.origin).toString();

  return createPortal(
    <ModalShell title={t("threads.handOff.title")} onClose={onClose} size="lg">
      <div className="space-y-4">
        {candidates.length === 0 ? <p className={FORM_HELP_TEXT_CLASS}>{t("threads.handOff.noMembers")}</p> : null}
        {offer === null && !forkOffered && candidates.length > 0 ? (
          <>
            <label className="block text-sm">
              <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.handOff.recipient")}</span>
              <select className={FORM_SELECT_CLASS} value={recipient} onChange={(event) => { setRecipient(event.target.value); }}>
                {candidates.map((member) => (
                  <option key={member.userId} value={member.userId}>{member.displayName}</option>
                ))}
              </select>
            </label>
            <fieldset className="space-y-2">
              {(["hostRole", "fork"] as const).map((option) => (
                <label key={option} className={`app-choice-card flex cursor-pointer items-start gap-3 p-3 ${kind === option ? "app-choice-card-selected" : ""}`}>
                  <input type="radio" name="hand-off" className="app-choice-input mt-1" checked={kind === option} onChange={() => { setKind(option); }} />
                  <span>
                    <span className="app-choice-title block text-sm">{t(`threads.handOff.kinds.${option}.title`, { entry: lastEntryNumber })}</span>
                    <span className="app-choice-description block text-xs">{t(`threads.handOff.kinds.${option}.description`)}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            <div className="flex justify-end gap-2">
              <AppButton variant="secondary" size="sm" onClick={onClose} disabled={busy}>{t("common.cancel")}</AppButton>
              <AppButton variant="primary" size="sm" onClick={send} disabled={busy || recipient === ""}>{t("threads.handOff.send")}</AppButton>
            </div>
          </>
        ) : null}
        {forkOffered ? <StatusMessage tone="success" title={t("threads.handOff.forkOfferedTitle")}>{t("threads.handOff.forkOfferedBody")}</StatusMessage> : null}
        {offer !== null && offerLink !== null ? (
          <StatusMessage tone={offer.state === "pending" ? "info" : "warning"} title={t(`threads.handOff.offerStates.${offer.state}`)}>
            <p>{t("threads.handOff.offerLinkHint", { expires: formatDateTime(offer.expiresAt, i18n.resolvedLanguage) })}</p>
            <code className="app-code-line mt-2 block break-all px-2 py-1 font-mono text-xs">{offerLink}</code>
            <div className="mt-2 flex gap-2">
              <AppButton variant="secondary" size="xs" onClick={() => { void navigator.clipboard.writeText(offerLink); }}>{t("threads.handOff.copyLink")}</AppButton>
              {offer.state === "pending" ? (
                <AppButton variant="danger" size="xs" disabled={busy} onClick={() => { withdraw(offer); }}>{t("threads.handOff.withdraw")}</AppButton>
              ) : null}
            </div>
          </StatusMessage>
        ) : null}
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      </div>
    </ModalShell>,
    document.body,
  );
}
