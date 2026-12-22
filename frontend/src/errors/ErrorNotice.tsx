import { useContext, type ReactNode } from "react";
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
  const message =
    ownReason ??
    remedy ??
    (pc === undefined ? (
      t(description.messageKey, values)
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

  if (compact) {
    return (
      <div className={className ?? "px-2 py-3 text-xs"} role="alert">
        <p className="app-status-text-error font-semibold">{title}</p>
        <p className="app-text-muted">{message}</p>
        {description.technicalDetail ? (
          <TechnicalDetail
            detail={description.technicalDetail}
            folded={description.technicalDetailFolded === true}
            className="app-text-muted"
          />
        ) : null}
        {description.agentMessage === undefined ? null : (
          <AgentWords words={description.agentMessage} className="app-text-muted" />
        )}
        {retry ? (
          <AppButton type="button" variant="secondary" size="xs" className="mt-2" onClick={retry}>
            {retryLabel}
          </AppButton>
        ) : null}
      </div>
    );
  }

  return (
    <div role="alert" className={className}>
      <StatusMessage tone={description.tone} title={title}>
        <p>{message}</p>
        {description.technicalDetail ? (
          <TechnicalDetail
            detail={description.technicalDetail}
            folded={description.technicalDetailFolded === true}
            className="mt-2 text-xs"
          />
        ) : null}
        {description.agentMessage === undefined ? null : (
          <AgentWords words={description.agentMessage} className="mt-2 text-xs" />
        )}
        {description.reportable ? <RequestReference requestId={description.requestId} /> : null}
        {retry || actions !== undefined ? (
          <div className="mt-3 flex flex-wrap gap-2">
            {retry ? (
              <AppButton type="button" variant="secondary" size="sm" onClick={retry}>
                {retryLabel}
              </AppButton>
            ) : null}
            {actions}
          </div>
        ) : null}
      </StatusMessage>
    </div>
  );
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
 * An agent's own failure words (D-4: redacted and bounded by the server), behind Details beside DMW's classified cause:
 * there for whoever needs them. Every notice of an agent's failure shows them through this one part.
 */
export function AgentWords({ words, className }: { words: string; className: string }) {
  const { t } = useTranslation();
  return <TechnicalDetail detail={t("errors.agentSaid", { words })} folded className={className} />;
}

/**
 * The server's own explanation, in English. A technical one, such as a tool's own message,
 * is folded behind Details: it is there for whoever needs it, not in the main text (P-C).
 */
function TechnicalDetail({ detail, folded, className }: { detail: string; folded: boolean; className: string }) {
  const { t } = useTranslation();
  const text = <p className="break-words font-mono">{folded ? detail : t("errors.technicalDetail", { detail })}</p>;
  if (!folded) return <div className={className}>{text}</div>;
  return (
    <details className={className}>
      <summary className="cursor-pointer">{t("errors.details")}</summary>
      <div className="mt-1">{text}</div>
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
