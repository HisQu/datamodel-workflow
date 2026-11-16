import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { listJoinLinks, revokeJoinLink, type JoinLink } from "../../../api/joinLinksApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import NewJoinLinkDialog from "./NewJoinLinkDialog";

/**
 * Project › Access, for whoever manages its people (#192.2; Johannes, 13 Nov: "we should have
 * sth like github here for managing those too to be able to revoke later"): the project's join
 * links, newest first, each with its group, who made it and when, how often it was used and
 * until when it holds; any not revoked yet is revoked at once, used up or expired too. New link
 * makes one.
 */
export default function JoinLinks({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listJoinLinks(projectId, signal), [projectId]);
  const { state, reload, refresh } = useLoad(load);
  const [making, setMaking] = useState(false);
  const [revoking, setRevoking] = useState<JoinLink | null>(null);

  return (
    <Section title={t("access.joinLinks.title")} hint={t("access.joinLinks.hint")}
      actions={<AppButton variant="secondary" size="sm" onClick={() => { setMaking(true); }}>{t("access.joinLinks.new")}</AppButton>}>
      {state.status !== "loaded" ? <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact={true} /> : (
        state.value.length === 0 ? <EmptyState>{t("access.joinLinks.none")}</EmptyState> : (
          <ul className="app-divide-y text-sm">
            {state.value.map((link) => (
              <JoinLinkRow key={link.linkId} link={link} onRevoke={() => { setRevoking(link); }} />
            ))}
          </ul>
        )
      )}
      {making ? <NewJoinLinkDialog projectId={projectId} onMade={refresh} onClose={() => { setMaking(false); }} /> : null}
      {revoking === null ? null : (
        <ConfirmAction title={t("access.joinLinks.revokeTitle", { group: revoking.groupName })} confirmLabel={t("access.joinLinks.revoke")} tone="danger"
          onConfirm={async () => { await revokeJoinLink(revoking.linkId); refresh(); }} onClose={() => { setRevoking(null); }}>
          <p>{t("access.joinLinks.revokeExplained")}</p>
        </ConfirmAction>
      )}
    </Section>
  );
}

function JoinLinkRow({ link, onRevoke }: { link: JoinLink; onRevoke: () => void }) {
  const { t, i18n } = useTranslation();
  const active = link.state === "active";
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-2">
      <div className="space-y-0.5">
        <p className="font-semibold">{link.groupName === "" ? t("access.joinLinks.groupGone") : link.groupName}</p>
        <p className="app-text-muted text-xs">
          {t("access.joinLinks.made", { name: link.madeBy === "" ? t("access.joinLinks.someone") : link.madeBy, at: formatDateTime(link.madeAt, i18n.language) })}
          {" · "}
          {t("access.joinLinks.uses", { uses: link.uses, maximum: link.maximumUses })}
          {" · "}
          {active ? null : `${t(`access.joinLinks.states.${link.state}`)} · `}
          {t(active ? "access.joinLinks.holdsUntil" : "access.joinLinks.heldUntil", { at: formatDateTime(link.expiresAt, i18n.language) })}
        </p>
      </div>
      {link.state === "revoked" ? null : <AppButton variant="secondary" size="sm" onClick={onRevoke}>{t("access.joinLinks.revoke")}</AppButton>}
    </li>
  );
}
