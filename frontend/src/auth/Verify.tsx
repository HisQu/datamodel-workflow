// https://datamodel.hisqu.com/auth/verify?token=...
import React, { useEffect, useState } from "react";

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

const VerifyEmail: React.FC = () => {
  const [status, setStatus] = useState<"pending"|"ok"|"error">("pending");
  const [message, setMessage] = useState("Bitte warten…");

  useEffect(() => {
    const sp = new URLSearchParams(window.location.search);
    const token = sp.get("token");
    if (!token) {
      setStatus("error");
      setMessage("Kein Token gefunden.");
      return;
    }
    const run = async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/verify-email/confirm`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ token }),
        });
        if (!res.ok) {
          const txt = await res.text();
          throw new Error(txt || `HTTP ${res.status}`);
        }
        setStatus("ok");
        setMessage("E-Mail erfolgreich verifiziert.");
      } catch (e: any) {
        setStatus("error");
        setMessage("Token ungültig oder abgelaufen.");
        console.error(e);
      }
    };
    run();
  }, []);

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <div className="w-full max-w-md rounded-xl border bg-white p-6 shadow">
        <h1 className="mb-2 text-xl font-semibold">E-Mail-Verifikation</h1>
        <p className={`mb-4 ${status==="error"?"text-red-600": status==="ok"?"text-green-600":"text-gray-600"}`}>
          {message}
        </p>
        <a href="/" className="inline-block rounded bg-black px-4 py-2 text-white hover:opacity-90">
          Weiter zur App
        </a>
      </div>
    </div>
  );
};

export default VerifyEmail;
