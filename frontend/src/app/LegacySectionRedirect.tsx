import { Navigate, useLocation } from "react-router";
import { documentsPathOfLegacy } from "../shared/routing/appPaths";

/** An address from before "Sources" became "Documents" (web-app.md WA-7): the same place,
 * with its query and fragment, under its new name. */
export default function LegacyDocumentsRedirect() {
  const { pathname, search, hash } = useLocation();
  return <Navigate to={documentsPathOfLegacy(pathname, search, hash)} replace={true} />;
}
