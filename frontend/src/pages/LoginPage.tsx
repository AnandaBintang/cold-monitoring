import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { Card, ErrorBox, Field } from "../components/ui";

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (user) return <Navigate to={from} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    const message = await login(username, password);
    setError(message);
    setBusy(false);
    if (!message) navigate(from, { replace: true });
  }

  return (
    <div className="login">
      <h1>Smart Cold Chain Monitoring</h1>
      <p className="muted">Masuk untuk memantau pengiriman.</p>
      <Card>
        <form className="stack" onSubmit={submit}>
          <Field label="Username">
            <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required autoFocus />
          </Field>
          <Field label="Kata sandi">
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
          </Field>
          <ErrorBox message={error} />
          <button className="btn" disabled={busy}>{busy ? "Memeriksa..." : "Masuk"}</button>
        </form>
      </Card>
    </div>
  );
}
