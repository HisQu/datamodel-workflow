import { useLocation } from "react-router";
import { projectAddressOf } from "../shared/routing/appPaths";
import { isOutsideProjects } from "../shared/routing/routeScopes";
import NotFoundPage from "./NotFoundPage";

/**
 * A path a project's router doesn't route (Q-37). A page outside every project, or a full
 * project address followed as a place, is the workspace's to move the tab to: nothing shows
 * meanwhile. Anything else is not a page of the app.
 */
export default function NotInThisProject() {
  const { pathname } = useLocation();
  return isOutsideProjects(pathname) || projectAddressOf(pathname) !== null ? null : <NotFoundPage />;
}
