import React, { useEffect, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { useNavigate } from "react-router-dom";

const LoginForm: React.FC = () => {
  const { login, register, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [loginField, setLoginField] = useState("");
  const [password, setPassword] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (isAuthenticated) {
      navigate("/app");
    }
  }, [isAuthenticated, navigate]);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      if (mode === "login") {
        await login(loginField, password);
      } else {
        await register(username, email, password);
        // after registry automatically log in
        await login(email || username, password);
      }
    } catch (e: any) {
      setErr(e?.message || "Failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen items-center justify-center bg-gray-50">
      <form onSubmit={onSubmit} className="w-full max-w-sm rounded-xl border p-6 shadow-sm bg-white">
        <h1 className="mb-4 text-xl font-semibold">{mode === "login" ? "Login" : "Registrieren"}</h1>

        {mode === "login" ? (
          <>
            <label className="block text-sm mb-1">E-Mail oder Benutzername</label>
            <input
              className="w-full mb-3 rounded border px-3 py-2"
              value={loginField}
              onChange={(e) => setLoginField(e.target.value)}
              autoComplete="username"
              required
            />
          </>
        ) : (
          <>
            <label className="block text-sm mb-1">Benutzername</label>
            <input
              className="w-full mb-3 rounded border px-3 py-2"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
            <label className="block text-sm mb-1">E-Mail</label>
            <input
              type="email"
              className="w-full mb-3 rounded border px-3 py-2"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </>
        )}

        <label className="block text-sm mb-1">Passwort</label>
        <input
          type="password"
          className="w-full mb-3 rounded border px-3 py-2"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          required
        />
        <div className="mb-3 text-right">
          <a href="/forgot" className="text-sm text-blue-600 underline">Passwort vergessen?</a>
        </div>

        {err && <div className="mb-3 text-sm text-red-600">{err}</div>}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded bg-black px-3 py-2 text-white hover:opacity-90 disabled:opacity-50"
        >
          {loading ? "Bitte warten…" : mode === "login" ? "Einloggen" : "Registrieren"}
        </button>

        <div className="mt-4 text-sm">
          {mode === "login" ? (
            <span>
              Noch kein Konto?{" "}
              <button type="button" className="text-blue-600 underline" onClick={() => setMode("register")}>
                Jetzt registrieren
              </button>
            </span>
          ) : (
            <span>
              Schon ein Konto?{" "}
              <button type="button" className="text-blue-600 underline" onClick={() => setMode("login")}>
                Zum Login
              </button>
            </span>
          )}
        </div>
      </form>
    </div>
  );
};

export default LoginForm;
