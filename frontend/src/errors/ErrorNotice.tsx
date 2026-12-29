import { Children, useContext, type ReactNode } from "react";
import { Trans, useTranslation } from "react-i18next";
import { refusalOfProblem } from "../api/access/decisions";
import AppButton from "../ui/buttons/AppButton";
import BlockedState from "../ui/feedback/BlockedState";
import StatusMessage from "../ui/feedback/StatusMessage";
import { decisionReason } from "../ui/feedback/refusalWords";
import { describeUiError, type UiErrorDescription } from "./errorDescriptions";
import { useIssueReport } from "./issueReportContext";
import { NoticePartsContext } from "./noticeParts";
import type { UiError } from "./uiError";

interface ErrorNoticeProps {
  error: UiError;
  /** Offered as "Try again" when the error is one that retrying can fix. */
  onRetry?: (() => void) | undefined;
  /** One line, for sidebars and small panes. */
  compact?: boolean;
  /** What failed, in the page's words, such as "Your PC list couldn't be loaded"; the error's own title otherwise. */
  title?: string;
  /** The page's more specific remedy when it knows the rejected operation's context. */
  message?: string;
  /** The label of the one field the request sent: what a refused value must be follows it. */
  fieldLabel?: string;
  /** Ways on beside "Try again", such as a page's ways out of an error that stopped it (`RouteErrorPage`). */
  actions?: ReactNode;
  className?: string;
}

/**
 * The one component that shows an error to the user (NFR-5). It says what happened and
 * what to do, in the user's language, from the error's kind and code. It stays in the pane
 * that failed; the rest of the app keeps working.
 */
export default function ErrorNotice({
  error,
  onRetry,
  compact = false,
  className,
  title: failedWhat,
  message: remedy,
  fieldLabel,
  actions,
}: ErrorNoticeProps) {
  const { t } = useTranslation();
  const parts = useContext(NoticePartsContext);
  // A call refused for a permission one lacks says what would open it, as every refusal does (GS-8).
  const refused = error.kind === "problem" ? refusalOfProblem(error.problem.details, null) : null;
  if (refused?.remedy != null) {
    return (
      <div role="alert" className={className ?? (compact ? "px-2 py-3" : undefined)}>
        <BlockedState decision={refused} />
        <WaysOn>{actions}</WaysOn>
      </div>
    );
  }

  const description = describeUiError(error);
  const values = description.messageValues;
  const named = description.namedProject;
  const title =
    failedWhat ??
    (named === undefined ? (
      t(description.titleKey, values)
    ) : (
      <Trans
        i18nKey={description.titleKey}
        values={values}
        components={{ project: parts === null ? <AnotherProject /> : <>{parts.projectName(named)}</> }}
      />
    ));
  const pc = description.namedPc;
  // A refusal no grant opens (DMW's own project, a project not active) says its own reason, never "ask an administrator".
  const ownReason = refused === null || refused.refusal === "missing_permission" ? null : decisionReason(t, refused);
  const said = t(description.messageKey, values);
  const message =
    ownReason ??
    remedy ??
    (pc === undefined ? (
      fieldLabel !== undefined && description.aboutField ? (
        `${fieldLabel}: ${said}`
      ) : (
        said
      )
    ) : (
      <NamedPcText connectorId={pc} i18nKey={description.messageKey} values={values} />
    ));
  // A tab on an older build recovers by loading the new one (F89), never by asking again.
  const reload =
    error.kind === "appOutdated"
      ? () => {
          window.location.reload();
        }
      : undefined;
  const retry = reload ?? (description.retryable ? onRetry : undefined);
  const retryLabel = t(reload === undefined ? "errors.retry" : "errors.reload");

  const details = (
    <ServerWords
      detail={description.technicalDetail}
      // The page's own remedy words the case where the reader has none.
      open={description.unworded === true && remedy === undefined && ownReason === null}
      agentWords={description.agentMessage}
    />
  );
  const waysOn = (
    <WaysOn>
      {retry ? (
        <AppButton type="button" variant="secondary" size={compact ? "xs" : "sm"} onClick={retry}>
          {retryLabel}
        </AppButton>
      ) : null}
      {actions}
    </WaysOn>
  );

  if (compact) {
    return (
      <div className={className ?? "px-2 py-3 text-xs"} role="alert">
        <p className="app-status-text-error font-semibold">{title}</p>
        <p className="app-text-muted">{message}</p>
        {details}
        {waysOn}
      </div>
    );
  }

  return (
    <div role="alert" className={className}>
      <StatusMessage tone={description.tone} title={title}>
        <p>{message}</p>
        {details}
        {description.reportable ? <RequestReference requestId={description.requestId} /> : null}
        {waysOn}
      </StatusMessage>
    </div>
  );
}

/** What a person can do next: "Try again", then the page's own ways on, in every form of the notice. */
function WaysOn({ children }: { children: ReactNode }) {
  return Children.toArray(children).length === 0 ? null : <div className="mt-2 flex flex-wrap gap-2">{children}</div>;
}

/**
 * A text that names the PC a refusal happened on as `{{pc}}`: by its name where it is one of
 * the reader's own, online or not, as the Thread's hosting line names it; "the host's PC"
 * otherwise, since another person's PC stays unnamed (TA-4).
 */
function NamedPcText({
  connectorId,
  i18nKey,
  values,
}: {
  connectorId: string;
  i18nKey: string;
  values: UiErrorDescription["messageValues"];
}) {
  const { t } = useTranslation();
  const parts = useContext(NoticePartsContext);
  const say = (name: string | null) => t(i18nKey, { ...values, pc: name ?? t("threads.toolApproval.hostPc") });
  return <>{parts === null ? say(null) : parts.pcName(connectorId, say)}</>;
}

/** A project the reader can't see named, or any project outside the working app: "of another project". */
export function AnotherProject() {
  const { t } = useTranslation();
  return <span>{t("errors.anotherProject")}</span>;
}

/**
 * What is there for whoever needs it, never in the main text (P-C, PRV-196): the server's own sentence, in
 * English, and an agent's own failure words (D-4: redacted and bounded by the server). One fold for both; a
 * sentence that alone says what to do (`unworded`) stands `open` before it.
 */
export function ServerWords({
  detail,
  open = false,
  agentWords,
}: {
  detail: string | null;
  open?: boolean;
  agentWords?: string | undefined;
}) {
  const { t } = useTranslation();
  if (open && detail !== null)
    return (
      <>
        <p lang="en" className="mt-1 break-words">
          {detail}
        </p>
        <ServerWords detail={null} agentWords={agentWords} />
      </>
    );
  if (detail === null && agentWords === undefined) return null;
  return (
    <details className="app-text-muted mt-1 text-xs">
      <summary className="cursor-pointer">{t("errors.details")}</summary>
      {detail === null ? null : <p className="mt-1 break-words font-mono">{detail}</p>}
      {agentWords === undefined ? null : (
        <p className="mt-1 break-words font-mono">{t("errors.agentSaid", { words: agentWords })}</p>
      )}
    </details>
  );
}

/** A fault of DMW's own, offered for a report (PRV-182), with its request's reference where it has one, as Sentry's
 * and GitHub's error pages show it: in the working app a button opens "Report a problem" with the reference filled
 * in (F13); elsewhere, such as sign-in, the user is asked to quote it. Any other error says what to do, no ID (P-F). */
function RequestReference({ requestId }: { requestId: string | null }) {
  const { t } = useTranslation();
  const openIssueReport = useIssueReport();
  if (openIssueReport === null) {
    return requestId === null ? null : <p className="mt-2 text-xs">{t("errors.requestReference", { requestId })}</p>;
  }
  return (
    <p className="mt-2 text-xs">
      <AppButton
        variant="secondary"
        size="xs"
        onClick={() => {
          openIssueReport(requestId === null ? {} : { reference: requestId });
        }}
      >
        {t("errors.reportThis")}
      </AppButton>
      {requestId === null ? null : (
        <>
          {" · "}
          {/* Wraps at the reference's hyphens, never inside a run of letters (3 Dec, 360 px). */}
          <span className="break-words font-mono">{t("errors.referenceLabel", { requestId })}</span>
        </>
      )}
    </p>
  );
}
