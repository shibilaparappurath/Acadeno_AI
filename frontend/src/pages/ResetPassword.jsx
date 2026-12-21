import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";

/** Public page opened from the e-mail link: choose a new password. The link works once and expires. */
export default function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [info, setInfo] = useState(null);
  const [err, setErr] = useState("");
  const [form, setForm] = useState({ password: "", confirm: "" });
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState("");

  useEffect(() => {
    if (!token) { setErr("This link is incomplete."); return; }
    api.get(`/auth/reset-password/${encodeURIComponent(token)}`).then(setInfo).catch((e) => setErr(e.message));
  }, [token]);

  const submit = async (e) => {
    e.preventDefault(); setErr("");
    if (form.password !== form.confirm) { setErr("The two passwords do not match."); return; }
    setBusy(true);
    try { const r = await api.post("/auth/reset-password", { token, password: form.password }); setDone(r.message); setInfo(null); }
    catch (e2) { setErr(e2.message); } finally { setBusy(false); }
  };

  return (
    <div className="login">
      <div className="login-copy"><h1>Choose a new password</h1><p>Pick a password you have not used here before. The link works once.</p></div>
      <form className="login-card" onSubmit={submit}>
        <h2>New password</h2>
        {done && <div className="state ok" role="status">{done}</div>}
        {err && <div className="state error" role="alert">{err}</div>}
        {info && !done && (
          <>
            <p className="muted">{info.name} · {info.email}</p>
            <label className="field"><span>New password (at least 8 characters)</span><input required type="password" minLength={8} autoFocus autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></label>
            <label className="field"><span>Repeat password</span><input required type="password" minLength={8} autoComplete="new-password" value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} /></label>
            <button className="btn primary" disabled={busy}>{busy ? "Saving…" : "Change password"}</button>
          </>
        )}
        {!info && !err && !done && <p role="status">Checking your link…</p>}
        {err && !done && <a className="link" href="/forgot-password">Request a new link</a>}
        <a className="link" href="/login">{done ? "Go to sign in" : "Back to sign in"}</a>
      </form>
    </div>
  );
}