import { QuestionMarkCircleIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { useSession } from "../../../session/sessionContext";
import { appPaths } from "../../../shared/routing/appPaths";
import AccountMenu from "../../../shell/AccountMenu";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import TopbarControl from "../../../ui/buttons/TopbarControl";
import LanguageThemeControls from "../../../ui/controls/LanguageThemeControls";
import { HELP_START } from "../helpArticles";
import { useHelpClose } from "../opening/helpOpening";
import HelpPageLink from "./HelpPageLink";
import HelpSearch from "./HelpSearch";

/**
 * The help's top bar: the app's name and "Help", search, and the app's own controls at the
 * right: "?", pressed while help shows, which leaves it, and the account menu, whose Personal
 * preferences change the theme and language for the app and the help alike. Before signing
 * in, the language and theme choices and the way to sign in stand there instead, as on the start page.
 */
export default function HelpTopBar() {
  const { t } = useTranslation();
  const { session } = useSession();
  const close = useHelpClose();
  return (
    <header className="app-topbar sticky top-0 z-50 flex h-16 items-center gap-3 px-4">
      <a href="#help-content" className="sr-only focus:not-sr-only">
        {t("help.skipToContent")}
      </a>
      <HelpPageLink place={HELP_START} className="flex shrink-0 items-baseline gap-2 text-xl font-semibold">
        {t("app.title")}
        <span className="text-base font-normal opacity-85">{t("help.title")}</span>
      </HelpPageLink>
      <HelpSearch className="mx-auto w-full max-w-md" />
      {session.status === "signedIn" ? null : (
        <LanguageThemeControls className="w-auto" compact={true} showLabels={false} slim={true} layout="inline" />
      )}
      <TopbarControl
        className="app-topbar-nav-button-active px-2"
        aria-pressed={true}
        aria-label={t("help.close")}
        title={t("help.close")}
        onClick={close}
      >
        <QuestionMarkCircleIcon className="h-5 w-5" aria-hidden="true" />
      </TopbarControl>
      {session.status === "signedOut" || session.status === "expired" ? (
        <ButtonLink to={appPaths.login()}>{t("app.toLogin")}</ButtonLink>
      ) : null}
      <AccountMenu />
    </header>
  );
}
