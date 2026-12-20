import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router";
import { appPaths, returnAfterSignInOf } from "../../shared/routing/appPaths";

/** The way back from an account page (setup, invitation, password reset) to sign-in, carrying
 * on where sign-in returns to, if this page was reached with one (a join link's). */
export default function BackToSignInLink() {
  const { t } = useTranslation();
  const location = useLocation();

  return (
    <Link
      to={appPaths.login()}
      state={returnAfterSignInOf(location.state)}
      className="app-link mt-4 inline-block text-sm underline"
    >
      {t("newAccount.backToLogin")}
    </Link>
  );
}
