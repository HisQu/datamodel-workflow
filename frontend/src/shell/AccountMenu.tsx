import { useContext } from "react";
import { useTranslation } from "react-i18next";
import { DraftGuardContext } from "../features/processAuthoring/draft/draftGuardContext";
import { useNavigate } from "react-router";
import { useSession } from "../session/sessionContext";
import { sessionPermits } from "../session/sessionMachine";
import { appPaths } from "../shared/routing/appPaths";
import InitialsAvatar from "../ui/avatars/InitialsAvatar";
import MenuButton, { type MenuSection } from "../ui/overlays/MenuButton";

/**
 * The account menu (F14, option A; `.local/ux-review/profile-menu/report.md` PM-3, PM-6):
 * the avatar is a menu button that opens and closes on click or tap, never on hover;
 * Escape and a click outside close it (`MenuButton`). Below whose account it is: Profile
 * and account, Personal preferences, Connectors, Administration for administrators, and
 * Sign out.
 */
export default function AccountMenu({ className }: { className?: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { session, signOut } = useSession();
  const { requestClose } = useContext(DraftGuardContext);
  if (session.status !== "signedIn") return null;
  const { account } = session.session;
  const go = (path: string) => () => { void navigate(path); };
  const sections: MenuSection[] = [
    {
      id: "personal",
      items: [
        { id: "profile", label: t("shell.account.profile"), action: { kind: "select", onSelect: go(appPaths.profile()) } },
        { id: "preferences", label: t("shell.account.preferences"), action: { kind: "select", onSelect: go(appPaths.profilePreferences()) } },
        { id: "connectors", label: t("shell.account.connectors"), action: { kind: "select", onSelect: go(appPaths.profileConnectors()) } },
      ],
    },
    {
      id: "administration",
      items: sessionPermits(session, "manage_installation")
        ? [{ id: "administration", label: t("administration.title"), action: { kind: "select", onSelect: go(appPaths.administrationAccounts()) } }]
        : [],
    },
    {
      id: "session",
      items: [{
        id: "signOut",
        label: t("profile.logout"),
        // Unsaved drafts are offered for saving first, as when leaving a page. If signing out
        // fails, the profile page's own Sign out shows why and can try again.
        action: { kind: "select", onSelect: () => { requestClose(() => { void signOut().then(() => navigate(appPaths.login()), () => navigate(appPaths.profile())); }); } },
      }],
    },
  ];
  return (
    <MenuButton
      className={className}
      align="right"
      width="md"
      sections={sections}
      header={
        <div className="flex items-center gap-3 px-3 py-2.5">
          <InitialsAvatar name={account.displayName} />
          <div className="min-w-0">
            <p className="app-title truncate text-sm font-semibold">{account.displayName}</p>
            <p className="app-text-muted break-all text-xs">{account.email}</p>
          </div>
        </div>
      }
      renderTrigger={(trigger) => (
        <button {...trigger} type="button" className="app-topbar-action rounded-full p-0.5 focus:outline-none focus:ring-2 focus:ring-white"
          aria-label={t("shell.account.open", { name: account.displayName })} title={account.displayName}>
          <InitialsAvatar name={account.displayName} />
        </button>
      )}
    />
  );
}
