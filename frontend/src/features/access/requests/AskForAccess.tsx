import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  askForAccess,
  listOwnRequests,
  withdrawRequest,
  type AccessRequest,
} from "../../../api/access/accessRequestsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { isProblemWithCode, toUiError } from "../../../errors/uiError";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";

/**
 * Ask for a missing permission, with an optional reason (accounts.md GS-8, redesign R3-5); once
 * one's own request waits, when it was asked, and Withdraw. Whoever could grant it sees it in
 * their list of requests.
 *
 * It is shown only where the person is refused now, so their own requests for this permission here
 * decide only whether one waits:
 *
 * | Their own requests here                        | Shows                          |
 * |------------------------------------------------|--------------------------------|
 * | none                                           | the form                       |
 * | one pending                                    | when it was asked, Withdraw    |
 * | granted before, and refused now (access ended) | the form: they may ask again   |
 * | declined, withdrawn or expired                 | the form                       |
 *
 * An answer that the request was asked or ended meanwhile (another tab, a decider) reads them again
 * before anything shows; where the latest requests don't hold it, a word says what happened.
 * A grant shows once the project's address is loaded again: the window reads its list of projects once.
 */
/** What happened meanwhile that one's latest requests don't show: asked already, or ended already. */
type Meanwhile = "asked" | "ended";

export default function AskForAccess({ projectId, needs }: { projectId: string | null; needs: string }) {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listOwnRequests(signal), []);
  const { state: own, reload } = useLoad(load);
  const [asked, setAsked] = useState<AccessRequest | null | undefined>(undefined);
  const [reason, setReason] = useState("");
  // A word on what happened meanwhile, for the read of one's requests it was said beside: a newer read says what holds.
  const [meanwhile, setMeanwhile] = useState<{ readonly word: Meanwhile; readonly beside: typeof own } | null>(null);
  const { state, submit } = useSubmission();
  // Asked or ended meanwhile, in another tab or by a decider: one's requests are read again before anything shows;
  // where they don't say (they hold the latest requests only), a word says what the server answered.
  const readAgain = async (caught: unknown, code: string, unmounted: AbortSignal) => {
    if (!isProblemWithCode(toUiError(caught), code)) throw caught;
    return listOwnRequests(unmounted);
  };

  if (own.status !== "loaded")
    return <LoadStatus state={own} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />;
  const waiting =
    asked !== undefined
      ? asked
      : (own.value.find(
          (request) => request.state === "pending" && request.projectId === projectId && request.needs === needs,
        ) ?? null);
  const pending = state.status === "submitting";

  if (waiting !== null) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p>{t("refusals.blocked.requested", { date: formatDateTime(waiting.requestedAt, i18n.language) })}</p>
        <AppButton
          variant="secondary"
          size="sm"
          disabled={pending}
          onClick={() => {
            submit(async (unmounted) => {
              try {
                await withdrawRequest(waiting.requestId);
              } catch (caught) {
                const now = (await readAgain(caught, "illegal_state_transition", unmounted)).find(
                  (request) => request.requestId === waiting.requestId,
                );
                if (now?.state === "pending") throw caught;
                if (now === undefined) setMeanwhile({ word: "ended", beside: own });
              }
              setAsked(null);
            });
          }}
        >
          {t("refusals.blocked.withdraw")}
        </AppButton>
        {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
      </div>
    );
  }
  return (
    <form
      className="space-y-2"
      onSubmit={(event) => {
        event.preventDefault();
        submit(async (unmounted) => {
          try {
            setAsked(await askForAccess(projectId, needs, reason.trim()));
            setReason("");
          } catch (caught) {
            const now = (await readAgain(caught, "resource_already_exists", unmounted)).find(
              (request) => request.state === "pending" && request.projectId === projectId && request.needs === needs,
            );
            if (now === undefined) setMeanwhile({ word: "asked", beside: own });
            else setAsked(now);
          }
        });
      }}
    >
      <Field label={t("refusals.blocked.reason")}>
        {(control) => (
          <TextArea
            {...control}
            className={FORM_CONTROL_CLASS}
            rows={1}
            singleLine
            value={reason}
            maxLength={500}
            disabled={pending}
            onChange={(event) => {
              setReason(event.target.value);
            }}
          />
        )}
      </Field>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
      {meanwhile?.beside !== own ? null : (
        <p role="status">
          {meanwhile.word === "asked" ? t("refusals.blocked.askedAlready") : t("refusals.blocked.endedAlready")}
        </p>
      )}
      <div className="flex justify-end">
        <AppButton type="submit" variant="primary" size="sm" disabled={pending}>
          {t("refusals.blocked.ask")}
        </AppButton>
      </div>
    </form>
  );
}
