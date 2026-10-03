import { Outlet } from "@tanstack/react-router";
import { useAuth } from "../auth";
import Login from "./Login";

export default function Application() {
  const { account, initialized } = useAuth();
  if (!initialized) return <p className="pane-empty">Opening workspace…</p>;
  return account ? <Outlet /> : <Login />;
}
