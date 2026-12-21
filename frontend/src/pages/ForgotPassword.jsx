import { useState } from "react";
import { api } from "../api";

/** Public page: ask for a password reset link. The answer is always the same, whether or not the address has an account. */
export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [done, setDone] = useState("");

  const submit = async (e) => {
    e.preventDefault(); setErr(""); setBusy(true);
    try { const r = await api.post("/auth/forgot-password", { email: email.trim() }); setDone(r.message); }
    catch (e2) { setErr(e2.message); } finally { setBusy(false); }
  };

  return (
    <div className="login">
      <div className="login-copy"><h1>Forgot your password?</h1><p>Enter the e-mail address of your account. If it exists, we send you a link to choose a new password.</p></div>
      <form className="login-card" onSubmit={submit}>
        <h2>Reset password</h2>
        {done ? (
          <>
            <div className="state ok" role="status">{done}</div>
            <p className="muted">Check your inbox and your spam folder. The link works once.</p>
          </>
        ) : (
          <>
            <label className="field"><span>E-mail</span><input type="email" required autoFocus value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" /></label>
            {err && <div className="state error" role="alert">{err}</div>}
            <button className="btn primary" disabled={busy || !email.trim()}>{busy ? "Sending…" : "Send reset link"}</button>
          </>
        )}
        <a className="link" href="/login">Back to sign in</a>
      </form>
    </div>
  );
}