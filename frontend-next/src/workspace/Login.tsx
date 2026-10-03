import { useState } from "react";
import { useAuth } from "../auth";

export default function Login() {
  const { login } = useAuth();
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  return <main className="login"><form className="app-card" onSubmit={event => {
    event.preventDefault(); setPending(true); setError("");
    void login(name, password).catch(reason => setError(reason instanceof Error ? reason.message : "Login failed"))
      .finally(() => setPending(false));
  }}>
    <h1>Datamodel Workflow</h1>
    <label>Username or email<input className="app-input" autoComplete="username" required value={name} onChange={event => setName(event.target.value)} /></label>
    <label>Password<input className="app-input" type="password" autoComplete="current-password" required value={password} onChange={event => setPassword(event.target.value)} /></label>
    {error && <p role="alert">{error}</p>}
    <button className="app-button app-button-primary" disabled={pending}>Log in</button>
  </form></main>;
}
