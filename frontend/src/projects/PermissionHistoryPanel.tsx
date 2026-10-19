import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listPermissionHistory, type HistoryPerson, type PermissionEvent } from "../api/permissionHistoryApi";
import { readProject } from "../api/projectsApi";
import ErrorNotice from "../errors/ErrorNotice";
import { formatDateTime } from "../shared/formatting/dateTimes";
import { useLoad } from "../shared/loading/useLoad";
import LoadingIndicator from "../ui/feedback/LoadingIndicator";
import ExpandableSection from "../ui/layout/ExpandableSection";

/**
 * Which permissions existed when in one project (Q-67): every grant and revocation of a
 * membership, role or curation, newest last. Shown to those who manage the project's members.
 * Review decisions keep counting after a revocation; this says what the reviewer held then.
 */
export default function PermissionHistoryPanel({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const [expanded, setExpanded] = useState(false);
  const loadProject = useCallback((signal: AbortSignal) => readProject(projectId, signal), [projectId]);
  const { state: project } = useLoad(loadProject);

  if (project.status !== "loaded" || !project.value.permittedActions.has("manage_members")) {
    return null;
  }
  return (
    <ExpandableSection
      title={t("permissionHistory.title")}
      expanded={expanded}
      onToggle={() => {
        setExpanded((open) => !open);
      }}
    >
      {expanded ? <HistoryList projectId={projectId} /> : null}
    </ExpandableSection>
  );
}

function HistoryList({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listPermissionHistory(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);

  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  if (state.value.length === 0) {
    return <p className="app-text-muted text-sm">{t("permissionHistory.empty")}</p>;
  }
  return (
    <ol className="app-divide-y text-sm">
      {[...state.value].reverse().map((event) => (
        <HistoryEntry key={event.eventId} event={event} />
      ))}
    </ol>
  );
}

function HistoryEntry({ event }: { event: PermissionEvent }) {
  const { t, i18n } = useTranslation();
  const scope =
    event.itemKind === null
      ? null
      : event.itemId === null
        ? t("permissionHistory.everyItemOf", { kind: event.itemKind })
        : t("permissionHistory.oneItemOf", { kind: event.itemKind, item: event.itemId });

  return (
    <li className="space-y-0.5 py-2">
      <p>
        <span className="font-semibold">{nameOf(event.person, t("permissionHistory.removedAccount"))}</span>{" "}
        {t(`permissionHistory.changes.${event.change}`, {
          role: event.role === null ? "" : t(`permissionHistory.roles.${event.role}`),
          scope: scope ?? "",
        })}
      </p>
      <p className="app-text-muted text-xs">
        {formatDateTime(event.at, i18n.language)} ·{" "}
        {event.actor === null
          ? t("permissionHistory.reconstructed")
          : t("permissionHistory.by", { name: nameOf(event.actor, t("permissionHistory.removedAccount")) })}
      </p>
    </li>
  );
}

function nameOf(person: HistoryPerson, fallback: string): string {
  return person.displayName ?? fallback;
}
