import { useLocation, useParams } from "react-router";
import { appPaths, placeAddress } from "../shared/routing/appPaths";
import PaneRedirect from "./PaneRedirect";

/** A project's settings at their address from before Q-37, `/projects/<id>/settings/…`: the same tab of `/p/<id>/settings`. */
export default function LegacyProjectSettingsRedirect() {
  const { projectId = "", "*": rest = "" } = useParams();
  const { search, hash } = useLocation();
  const place = `${appPaths.projectSettings()}${rest === "" ? "" : `/${rest}`}${search}${hash}`;
  return <PaneRedirect to={placeAddress(projectId, place)} />;
}
