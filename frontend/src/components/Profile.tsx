import React, { useEffect, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { useNavigate } from "react-router-dom";

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

type Me = { id: string; username: string; email: string; email_verified: boolean };

const Profile: React.FC = () => {
  const { fetchJSON, logout, isAuthenticated } = useAuth();
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [resendMsg, setResendMsg] = useState<string | null>(null);
  const [authInitialized, setAuthInitialized] = useState(false);
  const navigate = useNavigate();

  // Hack to avoid the not logged in error when auth state is not yet initialized, maybe move this
  // to the auth context later
  useEffect(() => {
    const timer = setTimeout(() => {
        setAuthInitialized(true);
    }, 100);
    return () => clearTimeout(timer);
   }, []);

  useEffect(() => {
    if (!authInitialized) return;
    const run = async () => {
      try {
        const data = await fetchJSON<Me>(`${API_BASE}/auth/me`);
        setMe(data);
      } catch (e: any) {
        setErr("Konnte Profil nicht laden.");
      } finally {
        setLoading(false);
      }
    };
    if (isAuthenticated) run();
    else {
      setLoading(false);
      setErr("Nicht eingeloggt.");
    }
  }, [fetchJSON, isAuthenticated, authInitialized]);

  const handleResend = async () => {
    if (!me) return;
    setResendState("sending");
    setResendMsg(null);
    try {
      await fetchJSON(`${API_BASE}/auth/verify-email/request`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: me.email }),
      });
      setResendState("sent");
      setResendMsg("Bestätigungs-E-Mail wurde gesendet. Bitte Posteingang prüfen.");
    } catch {
      setResendState("error");
      setResendMsg("Senden fehlgeschlagen. Bitte später erneut versuchen.");
    }
  };

  const handleLogout = async () => {
    try {
      await logout();
    } finally {
      navigate("/"); // back to home
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-gray-600">
        Lädt Profil…
      </div>
    );
  }

  if (err) {
    return (
      <div className="flex min-h-screen items-center justify-center text-red-600">
        {err}
      </div>
    );
  }

  if (!me) return null;

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <div className="w-full max-w-lg rounded-xl border bg-white p-6 shadow">
        <h1 className="mb-4 text-xl font-semibold">Profil</h1>

        <div className="space-y-2 text-sm">
          <div><span className="font-medium">Benutzername:</span> {me.username}</div>
          <div><span className="font-medium">E-Mail:</span> {me.email}</div>
          <div>
            <span className="font-medium">Status:</span>{" "}
            {me.email_verified ? (
              <span className="inline-block rounded bg-green-100 px-2 py-0.5 text-green-700">verifiziert</span>
            ) : (
              <span className="inline-block rounded bg-amber-100 px-2 py-0.5 text-amber-700">nicht verifiziert</span>
            )}
          </div>
        </div>

        {!me.email_verified && (
          <div className="mt-4">
            <button
              onClick={handleResend}
              disabled={resendState === "sending" || resendState === "sent"}
              className="w-full rounded bg-amber-600 px-3 py-2 text-white hover:bg-amber-700 disabled:opacity-60"
            >
              {resendState === "sending" ? "Sende…" : resendState === "sent" ? "E-Mail gesendet" : "E-Mail erneut senden"}
            </button>
            {resendMsg && (
              <div className={`mt-2 text-sm ${resendState === "error" ? "text-red-600" : "text-gray-700"}`}>
                {resendMsg}
              </div>
            )}
          </div>
        )}

        <div className="mt-6 flex items-center justify-between">
          <a href="/" className="text-sm text-blue-600 underline">Zurück</a>
          <button
            onClick={handleLogout}
            className="rounded bg-red-600 px-3 py-2 text-white hover:bg-red-700"
          >
            Logout
          </button>
        </div>
      </div>
    </div>
  );
};

export default Profile;
