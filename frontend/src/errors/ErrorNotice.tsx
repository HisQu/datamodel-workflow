import { useContext } from "react";
import { Trans, useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useIssueReport } from "../features/issueReports/issueReportContext";
import { ProjectContext } from "../projects/projectContext";
import { appPaths } from "../shared/routing/appPaths";
import AppButton from "../ui/buttons/AppButton";
import StatusMessage from "../ui/feedback/StatusMessage";
import { describeUiError } from "./errorDescriptions";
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
  className?: string;
}

/**
 * The one component that shows an error to the user (NFR-5). It says what happened and
 * what to do, in the user's language, from the error's kind and code. It stays in the pane
 * that failed; the rest of the app keeps working.
 */
export default function ErrorNotice({ error, onRetry, compact = false, className, title: failedWhat, message: remedy }: ErrorNoticeProps) {
  const { t } = useTranslation();

  const description = describeUiError(error);
  const project = useNamedProject(description.namedProject);
  const values = description.messageValues;
  // A project the title names is a link to it where the reader may open it (P-B), else plain.
  // Its name is the element's own text, never parsed as markup (Sol B1).
  const name = project?.name ?? t("errors.anotherProject");
  const named = project?.opens === undefined ? <span>{name}</span> : <Link to={appPaths.projectSettings(project.opens)} className="app-link">{name}</Link>;
  const title = failedWhat ?? (project === null ? t(description.titleKey, values) : <Trans i18nKey={description.titleKey} values={values} components={{ project: named }} />);
  const message = remedy ?? t(description.messageKey, values);
  // A tab on an older build recovers by loading the new one (F89), never by asking again.
  const reload = error.kind === "appOutdated" ? () => { window.location.reload(); } : undefined;
  const retry = reload ?? (description.retryable ? onRetry : undefined);
  const retryLabel = t(reload === undefined ? "errors.retry" : "errors.reload");

  if (compact) {
    return (
      <div className={className ?? "px-2 py-3 text-xs"} role="alert">
        <p className="app-status-text-error font-semibold">{title}</p>
        <p className="app-text-muted">{message}</p>
        {description.technicalDetail ? <TechnicalDetail detail={description.technicalDetail} folded={description.technicalDetailFolded === true} className="app-text-muted" /> : null}
        {description.requestId ? <RequestReference requestId={description.requestId} /> : null}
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
          <TechnicalDetail detail={description.technicalDetail} folded={description.technicalDetailFolded === true} className="mt-2 text-xs" />
        ) : null}
        {description.requestId ? <RequestReference requestId={description.requestId} /> : null}
        {retry ? (
          <AppButton type="button" variant="secondary" size="sm" className="mt-3" onClick={retry}>
            {retryLabel}
          </AppButton>
        ) : null}
      </StatusMessage>
    </div>
  );
}

/**
 * A project the text names, as the projects list has it (the web's one owner of project
 * names): its name, and its ID where the reader may open it; `null` where the text names
 * none. Outside the projects, as at sign-in, it has neither.
 */
function useNamedProject(projectId: string | undefined): { readonly name: string | null; readonly opens?: string } | null {
  const context = useContext(ProjectContext);
  if (projectId === undefined) return null;
  const listed = context?.projects.status === "loaded" ? context.projects.value.find((candidate) => candidate.projectId === projectId) : undefined;
  if (listed === undefined || context === null) return { name: null };
  return context.mayChoose(listed) ? { name: listed.name, opens: listed.projectId } : { name: listed.name };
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

/** The request's reference, as Sentry's and GitHub's error pages show it: in the working app
 * a link opens "Report a problem" with the reference filled in (F13); elsewhere, such as
 * sign-in, the user is asked to quote it. */
function RequestReference({ requestId }: { requestId: string }) {
  const { t } = useTranslation();
  const openIssueReport = useIssueReport();
  if (openIssueReport === null) {
    return <p className="mt-2 text-xs">{t("errors.requestReference", { requestId })}</p>;
  }
  return (
    <p className="mt-2 text-xs">
      <AppButton variant="secondary" size="xs" onClick={() => { openIssueReport({ reference: requestId }); }}>
        {t("errors.reportThis")}
      </AppButton>
      {" · "}
      <span className="break-all font-mono">{t("errors.referenceLabel", { requestId })}</span>
    </p>
  );
}
