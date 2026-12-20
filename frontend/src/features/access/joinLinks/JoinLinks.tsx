import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import type { AccessList } from "../../../api/access/accessModel";
import { listJoinLinks, revokeJoinLink, type JoinLink } from "../../../api/joinLinksApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import type { GroupNamer } from "../model/groupNames";
import NewJoinLinkDialog from "./NewJoinLinkDialog";

/**
 * Project › Access, for whoever manages its people (#192.2; Johannes, 13 Nov: "we should have
 * sth like github here for managing those too to be able to revoke later"): the project's join
 * links, newest first, each with its group, who made it and when, how many of its places are
 * used (a use can stay spent when a join's membership write failed, so not "people joined") and
 * when the link expires. An active or used-up link is revoked at once; a used-up one
 * still can be, since a use given back after a failed join could be taken again
 * (`JoinLinkRepository.give_back`). An expired one never admits again, so revoking it would
 * change nothing and is not offered. New link makes one, starting at `preset`, the group the
 * project's new members join. With `group`, on a group's page (walk 4 of 17 Nov), only the links
 * into that group, and a new one starts there. Groups are named as the project's list names them
 * (`groupNamer`).
 */
export default function JoinLinks({
  projectId,
  list,
  namer,
  preset,
  group,
  mayMake = true,
  unavailable,
}: JoinLinksProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listJoinLinks(projectId, signal), [projectId]);
  const { state, reload, refresh } = useLoad(load);
  const shown =
    state.status === "loaded" ? state.value.filter((link) => group === undefined || link.groupId === group) : [];
  const [making, setMaking] = useState(false);
  const [revoking, setRevoking] = useState<JoinLink | null>(null);

  return (
    <Section
      title={t("access.joinLinks.title")}
      hint={t("access.joinLinks.hint")}
      actions={
        mayMake ? (
          <AppButton
            variant="secondary"
            size="sm"
            unavailable={unavailable}
            onClick={() => {
              setMaking(true);
            }}
          >
            {t("access.joinLinks.new")}
          </AppButton>
        ) : undefined
      }
    >
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />
      ) : shown.length === 0 ? (
        <EmptyState>{t("access.joinLinks.none")}</EmptyState>
      ) : (
        <ul className="app-divide-y text-sm">
          {shown.map((link) => (
            <JoinLinkRow
              key={link.linkId}
              link={link}
              groupName={namer.name(link.groupId, link.groupName)}
              onRevoke={() => {
                setRevoking(link);
              }}
            />
          ))}
        </ul>
      )}
      {making ? (
        <NewJoinLinkDialog
          projectId={projectId}
          list={list}
          namer={namer}
          preset={group ?? preset}
          onMade={refresh}
          onClose={() => {
            setMaking(false);
          }}
        />
      ) : null}
      {revoking === null ? null : (
        <ConfirmAction
          title={t("access.joinLinks.revokeTitle", { group: namer.name(revoking.groupId, revoking.groupName) })}
          confirmLabel={t("access.joinLinks.revoke")}
          tone="danger"
          onConfirm={async () => {
            await revokeJoinLink(revoking.linkId);
            refresh();
          }}
          onClose={() => {
            setRevoking(null);
          }}
        >
          <p>
            {t(revoking.state === "used_up" ? "access.joinLinks.revokeUsedUp" : "access.joinLinks.revokeExplained")}
          </p>
        </ConfirmAction>
      )}
    </Section>
  );
}

interface JoinLinksProps {
  projectId: string;
  list: AccessList;
  namer: GroupNamer;
  /** Where a new link starts: the project's new-member group. */
  preset?: string;
  /** The group whose page this is: only its links, and a new one starts there. */
  group?: string;
  /** Whether New join link is offered: on a group's page, only for a group one may invite into. */
  mayMake?: boolean;
  /** Why New join link can only lead nowhere (no group one may give), shown instead of opening it. */
  unavailable?: string | undefined;
}

function JoinLinkRow({ link, groupName, onRevoke }: { link: JoinLink; groupName: string; onRevoke: () => void }) {
  const { t, i18n } = useTranslation();
  const at = formatDateTime(link.expiresAt, i18n.language);
  // Revoked, the expiry no longer matters; expired, it is when the link stopped.
  const stateAndExpiry = {
    active: t("access.joinLinks.expiresAt", { at }),
    used_up: `${t("access.joinLinks.states.used_up")} · ${t("access.joinLinks.expiresAt", { at })}`,
    expired: t("access.joinLinks.expiredAt", { at }),
    revoked: t("access.joinLinks.states.revoked"),
  }[link.state];
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-2">
      <div className="space-y-0.5">
        <p className="font-semibold">{groupName}</p>
        <p className="app-text-muted text-xs">
          {t("access.joinLinks.made", {
            name: link.madeBy === "" ? t("access.joinLinks.someone") : link.madeBy,
            at: formatDateTime(link.madeAt, i18n.language),
          })}
          {" · "}
          {t("access.joinLinks.placesUsed", { uses: link.uses, count: link.maximumUses })}
          {" · "}
          {stateAndExpiry}
        </p>
      </div>
      {link.state === "active" || link.state === "used_up" ? (
        <AppButton variant="secondary" size="sm" onClick={onRevoke}>
          {t("access.joinLinks.revoke")}
        </AppButton>
      ) : null}
    </li>
  );
}
