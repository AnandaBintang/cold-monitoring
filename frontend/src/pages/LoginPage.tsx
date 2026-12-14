import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { LOGO } from "../components/Layout";
import { ErrorBox, Field } from "../components/ui";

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
      <div className="wrap">
        <div className="brand">{LOGO}<span>Smart Cold Chain<small>Pemantauan suhu pengiriman</small></span></div>
        <div style={{ display: "grid", gap: 8 }}>
          <h1>Pantau suhu barang dingin selama perjalanan</h1>
          <p className="muted">Untuk vaksin, daging, susu, dan barang lain yang rusak bila terlalu panas atau terlalu dingin.</p>
        </div>
        <form className="panel form" onSubmit={submit}>
          <h2>Masuk</h2>
          <Field label="Username" htmlFor="l-user">
            <input id="l-user" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required autoFocus />
          </Field>
          <Field label="Kata sandi" htmlFor="l-pw">
            <input id="l-pw" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
          </Field>
          <ErrorBox message={error} />
          <button className="btn solid" disabled={busy}>{busy ? "Memeriksa..." : "Masuk"}</button>
        </form>
        <p className="muted small">Akun dibuat oleh Administrator. Lupa kata sandi: hubungi Administrator.</p>
      </div>
    </div>
  );
}
