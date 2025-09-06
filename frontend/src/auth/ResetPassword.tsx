// https://datamodel.hisqu.com/reset
import React, { useEffect, useState } from "react";
const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

const ResetPassword: React.FC = () => {
  const sp = new URLSearchParams(window.location.search);
  const token = sp.get("token") || "";
  const [pwd, setPwd] = useState("");
  const [pwd2, setPwd2] = useState("");
  const [state, setState] = useState<"idle"|"submitting"|"ok"|"error">("idle");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (!token) {
      setState("error");
      setMsg("Kein Token in der URL gefunden.");
    }
  }, [token]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (pwd !== pwd2) {
      setMsg("Passwörter stimmen nicht überein.");
      return;
    }
    setState("submitting");
    setMsg("");
    try {
      const res = await fetch(`${API_BASE}/auth/password-reset/confirm`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ token, new_password: pwd }),
      });
      if (!res.ok) throw new Error(String(res.status));
      setState("ok");
      setMsg("Passwort wurde geändert. Du kannst dich jetzt einloggen.");
    } catch {
      setState("error");
      setMsg("Token ungültig oder abgelaufen.");
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <form onSubmit={submit} className="w-full max-w-sm rounded-xl border bg-white p-6 shadow">
        <h1 className="mb-3 text-xl font-semibold">Neues Passwort</h1>
        <input
          type="password"
          placeholder="Neues Passwort"
          className="w-full mb-3 rounded border px-3 py-2"
          value={pwd}
          onChange={(e) => setPwd(e.target.value)}
          required
        />
        <input
          type="password"
          placeholder="Passwort bestätigen"
          className="w-full mb-3 rounded border px-3 py-2"
          value={pwd2}
          onChange={(e) => setPwd2(e.target.value)}
          required
        />
        <button
          type="submit"
          disabled={state === "submitting" || !token}
          className="w-full rounded bg-black px-3 py-2 text-white hover:opacity-90 disabled:opacity-50"
        >
          {state === "submitting" ? "Bitte warten…" : "Passwort setzen"}
        </button>
        {msg && <div className={`mt-3 text-sm ${state === "error" ? "text-red-600" : "text-gray-700"}`}>{msg}</div>}
        <a href="/" className="mt-4 inline-block text-sm text-blue-600 underline">Zurück zum Login</a>
      </form>
    </div>
  );
};

export default ResetPassword;
