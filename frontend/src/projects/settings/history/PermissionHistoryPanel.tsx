import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readAccessList } from "../../../api/access/accessApi";
import { listPermissionHistory, type PermissionEvent, type RulesRecord } from "../../../api/permissionHistoryApi";
import { groupNamer, type GroupNamer } from "../../../features/access";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { itemKindText } from "../../../features/workflows/inputCards/typeWords";
import { useProjects } from "../../projectContext";
import { isShownRule } from "../rules/shownRules";
import { personName, ruleName } from "../settingsTexts";
import { historyLines, type HistoryLine } from "./historyLines";
import { ruleValue, type RuleValueWords } from "./ruleValues";

/**
 * Which permissions existed when in one project (Q-67): every change of a group, its set, its
 * members, an inclusion and the order, the grants of before the switch, and every rule change
 * with its reason, newest first. The project's History tab, for those who manage its people.
 * Review decisions keep counting after a revocation; this says what the reviewer held then.
 * Groups read as their records named them, DMW's own in the user's language (`groupNamer`). A
 * rules record names each changed rule's value before and after it (walk 4 of 17 Nov), the
 * project's first only the value it set.
 */
export default function PermissionHistoryPanel({ projectId }: { projectId: string }) {
  const { t, i18n } = useTranslation();
  const { projects } = useProjects();
  const load = useCallback(
    (signal: AbortSignal) => Promise.all([listPermissionHistory(projectId, signal), readAccessList(projectId, signal)]),
    [projectId],
  );
  const { state, reload } = useLoad(load);

  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const [events, list] = state.value;
  if (events.length === 0) {
    return <p className="app-text-muted text-sm">{t("permissionHistory.empty")}</p>;
  }
  const namer = groupNamer(t, list);
  const words: Omit<RuleValueWords, "groupNamesThen"> = {
    t,
    language: i18n.resolvedLanguage,
    namer,
    ownGroups: list.groups.filter((group) => group.projectId === projectId),
    projectNames: new Map(projects.status === "loaded" ? projects.value.map((project) => [project.projectId, project.name]) : []),
  };
  return (
    <ol className="app-divide-y text-sm">
      {historyLines(events).reverse().map((line) => (
        <HistoryEntry key={line.first.eventId} line={line} namer={namer} words={words} />
      ))}
    </ol>
  );
}

function HistoryEntry({ line, namer, words }: { line: HistoryLine; namer: GroupNamer; words: Omit<RuleValueWords, "groupNamesThen"> }) {
  const { t, i18n } = useTranslation();
  const { first: event, itemKinds } = line;

  return (
    <li className="space-y-0.5 py-2">
      <p>
        {event.person === null ? null : <span className="font-semibold">{personName(t, event.person)} </span>}
        {itemKinds === null ? <EventText event={event} namer={namer} /> : t("permissionHistory.becameKindCurator", { count: itemKinds.length })}
      </p>
      {event.rules === null ? null : <RuleValues rules={event.rules} words={{ ...words, groupNamesThen: event.rules.groupNamesThen }} />}
      {itemKinds === null ? null : <p className="app-text-muted text-xs">{itemKinds.map((kind) => itemKindText(kind, t)).join(", ")}</p>}
      {event.reason === null || event.reason === "" ? null : <p className="text-xs">{t("permissionHistory.reason", { reason: event.reason })}</p>}
      <p className="app-text-muted text-xs">
        {formatDateTime(event.at, i18n.language)}
        {joinLinkMaker(event) !== null ? null : <>, {event.actor === null ? t("permissionHistory.reconstructed") : t("permissionHistory.by", { name: personName(t, event.actor) })}</>}
      </p>
    </li>
  );
}

/** Each changed rule's value: "from → to", or only the value the project's first record set. */
function RuleValues({ rules, words }: { rules: RulesRecord; words: RuleValueWords }) {
  const { t } = words;
  const { after, before } = rules;
  if (after === null) return null;
  const lines = rules.changed.filter(isShownRule).flatMap((name) => {
    const to = ruleValue(name, after, words);
    if (to === null) return [];
    const from = before === null ? null : ruleValue(name, before, words);
    const rule = ruleName(t, name);
    return [from === null || from === to ? t("permissionHistory.ruleSet", { rule, to }) : t("permissionHistory.ruleChanged", { rule, from, to })];
  });
  return lines.length === 0 ? null : <ul className="text-xs">{lines.map((text) => <li key={text}>{text}</li>)}</ul>;
}

/** For a join through a link: the link's maker, the event's actor, whose rights put the joiner in.
 * The line names them as the link's maker, not as who acted (walk 5 of 17 Nov). */
function joinLinkMaker(event: PermissionEvent): PermissionEvent["actor"] {
  return event.change === "group_member_added" && event.joinLinkId !== null ? event.actor : null;
}

function EventText({ event, namer }: { event: PermissionEvent; namer: GroupNamer }) {
  const { t } = useTranslation();
  const group = event.group === null ? "" : namer.recorded(event.group.groupId, event.group.name);
  if (event.rules !== null) {
    if (event.rules.reason === "") return <>{t("permissionHistory.rulesFromDefaults")}</>;
    // With the values, each rule is named once, in its own line below (walk 5 of 17 Nov).
    return event.rules.after !== null
      ? <>{t("permissionHistory.rulesChangedHeadline")}</>
      : <>{t("permissionHistory.rulesChanged", { rules: event.rules.changed.filter(isShownRule).map((name) => ruleName(t, name)).join(", ") })}</>;
  }
  if (event.curatedKinds !== null) {
    return event.curatedKinds.length === 0
      ? <>{t("permissionHistory.groupCurationTaken", { group })}</>
      : <>{t("permissionHistory.changes.group_curation_changed", { group, kinds: event.curatedKinds.map((kind) => itemKindText(kind, t)).join(", ") })}</>;
  }
  const maker = joinLinkMaker(event);
  if (maker !== null) return <>{t("permissionHistory.joinedThroughLinkOf", { group, maker: personName(t, maker) })}</>;
  if (event.change === "group_member_added" && event.joinLinkId !== null) {
    return <>{t("permissionHistory.joinedThroughLink", { group })}</>;
  }
  let scope = "";
  if (event.itemKind !== null) {
    const kind = itemKindText(event.itemKind, t);
    scope = event.itemId === null ? t("permissionHistory.everyItemOf", { kind }) : t("permissionHistory.oneItemOf", { kind });
  }
  return (
    <>
      {t(`permissionHistory.changes.${event.change}`, {
        role: event.role === null ? "" : t(`permissionHistory.roles.${event.role}`),
        scope,
        group,
      })}
    </>
  );
}
