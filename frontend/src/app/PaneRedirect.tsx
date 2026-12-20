import { useEffect } from "react";
import { useLocation } from "react-router";
import { usePaneRedirect, type AppPath } from "../shell/workspace";

/** An address of a page that went, replaced in its own pane, so the other pane stays (WA-10); the view its query and anchor name carries over. */
export default function PaneRedirect({ to }: { to: AppPath }) {
  const redirect = usePaneRedirect();
  const { search, hash } = useLocation();
  useEffect(() => {
    redirect(`${to}${search}${hash}`);
  }, [redirect, to, search, hash]);
  return null;
}
