import { Link } from "react-router-dom";
import { api } from "../api";
import { Icon } from "../icons";
import { useAuth } from "../auth";
import { Async, PageHead } from "../components/ent";
import { Panel, useFetch } from "../components/ui";
import { useState } from "react";
import { Confirm, Modal } from "../components/Modal";

const emptyForm = { name: "", email: "", employee_id: "", department: "", courses: [], cohort_ids: [] };
const pick = (cur, v) => (cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v]);

/** Add Mentor: the mentor gets an activation link and sets their own password. Mentors are assigned COURSES, not cohorts. */
export function AddMentor() {
  return (
    <>
      <PageHead title="Add Mentor" sub="The mentor receives an activation link and sets their own password. Passwords are never e-mailed." />
      <AddMentorForm />
    </>
  );
}

/** The form itself, so the Enrolment page can show it next to "Add student". */
export function AddMentorForm({ onAdded }) {
  const courses = useFetch("/courses");
  const cohorts = useFetch("/manage/cohorts");
  const [form, setForm] = useState(emptyForm);
  const [msg, setMsg] = useState("");
  const [sent, setSent] = useState(null);
  const invite = async (e) => {
    e.preventDefault(); setMsg(""); setSent(null);
    if (!form.cohort_ids.length) { setMsg("Choose the cohort this mentor will work with."); return; }
    try { const r = await api.post("/admin/system-users", { ...form, role: "mentor" }); setSent(r); setForm(emptyForm); onAdded?.(); } catch (err) { setMsg(err.message); }
  };
  return (
    <>
      {msg && <div className="state error" role="alert">{msg}</div>}
      {sent && <div className="state ok" role="status">{sent.message}{sent.dev_activation_link && <div className="secret"><span>Dev mail console:</span><code>{sent.dev_activation_link}</code></div>}</div>}
      <Panel title="Mentor Details">
        <form className="stack" onSubmit={invite}>
          <div className="map-grid">
            <label className="field"><span>Full Name</span><input required maxLength={120} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
            <label className="field"><span>E-mail</span><input required type="email" maxLength={160} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
            <label className="field"><span>Employee ID</span><input required maxLength={30} value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })} /></label>
            <label className="field"><span>Department</span><input required maxLength={80} value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} /></label>
          </div>
          <fieldset className="plain"><legend className="muted">Courses This Mentor Trains (Students From Every Cohort)</legend>
            <div className="filters wrap">{(courses.data ?? []).map((c) => <label key={c} className="check"><input type="checkbox" checked={form.courses.includes(c)} onChange={() => setForm({ ...form, courses: pick(form.courses, c) })} />{c}</label>)}</div></fieldset>
          <fieldset className="plain"><legend className="muted">Cohort (required): the mentor sees these cohorts' students on the courses above</legend>
            <div className="filters wrap">{(cohorts.data ?? []).filter((c) => c.status !== "archived").map((c) => <label key={c.id} className="check"><input type="checkbox" checked={form.cohort_ids.includes(c.id)} onChange={() => setForm({ ...form, cohort_ids: pick(form.cohort_ids, c.id) })} />{c.name}{c.duration_months ? ` (${c.duration_months} months)` : ""}</label>)}
              {cohorts.data && !cohorts.data.some((c) => c.status !== "archived") && <span className="muted">No cohort yet. Create one under Cohort first.</span>}</div></fieldset>
          <div><button className="btn primary">Send Invitation</button></div>
        </form>
      </Panel>
    </>
  );
}

export function Mentors() {
  const s = useFetch("/mentors");
  const { user } = useAuth();
  const admin = user.role === "admin";
  const courses = useFetch(admin ? "/courses" : null);
  const [msg, setMsg] = useState("");
  const [ok, setOk] = useState("");
  const [edit, setEdit] = useState(null);   // {id, courses}
  const cohortList = useFetch(admin ? "/manage/cohorts" : null);
  const [editC, setEditC] = useState(null);   // {id, cohort_ids}
  const [del, setDel] = useState(null);
  const saveCohorts = async () => {
    try { await api.put(`/mentors/${editC.id}/cohorts`, { cohort_ids: editC.cohort_ids }); setEditC(null); s.reload(); } catch (e) { setMsg(e.message); }
  };
  const saveCourses = async () => {
    try { await api.put(`/mentors/${edit.id}/courses`, { courses: edit.courses }); setEdit(null); s.reload(); } catch (e) { setMsg(e.message); }
  };
  return (
    <>
      <PageHead title="Mentors" sub="Each mentor is assigned a cohort and the courses they train, and sees those students.">
        {admin && <Link className="btn primary" to="/registry?tab=mentor">Add Mentor</Link>}
      </PageHead>
      {msg && <div className="state error" role="alert">{msg}</div>}
      {ok && <div className="state ok" role="status">{ok}</div>}
      <Async state={s} empty={(d) => d.length === 0}>
        {(rows) => (
          <Panel title="All Mentors"><div className="table-wrap"><table><thead><tr><th>Mentor</th><th>Employee ID</th><th>Courses</th><th>Active Students</th><th>Cohort</th><th>Status</th>{admin && <th></th>}</tr></thead><tbody>
            {rows.map((m) => (
              <tr key={m.id}><td><strong>{m.name}</strong><small>{m.email}{m.department ? ` · ${m.department}` : ""}</small></td><td>{m.employee_id ?? "–"}</td>
                <td>{edit?.id === m.id ? (
                  <div className="stack">{(courses.data ?? []).map((c) => <label key={c} className="check"><input type="checkbox" checked={edit.courses.includes(c)} onChange={() => setEdit({ ...edit, courses: pick(edit.courses, c) })} />{c}</label>)}
                    <div className="row-end"><button className="btn small" onClick={() => setEdit(null)}>Cancel</button><button className="btn small primary" onClick={saveCourses}>Save</button></div></div>
                ) : (
                  <>{m.courses.length ? m.courses.map((c) => <span key={c} className="chip st-info" style={{ marginRight: 4 }}>{c}</span>) : <span className="muted">None Assigned</span>}
                    {admin && <button className="icon-btn pen" title="Edit courses" aria-label={`Edit courses for ${m.name}`} onClick={() => setEdit({ id: m.id, courses: m.courses })}><Icon name="Pencil" size={15} /></button>}</>
                )}</td>
                <td>{m.students}</td>
                <td>{editC?.id === m.id ? (
                  <div className="stack">{(cohortList.data ?? []).filter((c) => c.status !== "archived").map((c) => <label key={c.id} className="check"><input type="checkbox" checked={editC.cohort_ids.includes(c.id)} onChange={() => setEditC({ ...editC, cohort_ids: pick(editC.cohort_ids, c.id) })} />{c.name}</label>)}
                    <div className="row-end"><button className="btn small" onClick={() => setEditC(null)}>Cancel</button><button className="btn small primary" disabled={!editC.cohort_ids.length} onClick={saveCohorts}>Save</button></div></div>
                ) : (
                  <>{(m.cohort_names ?? []).length ? m.cohort_names.map((c) => <span key={c} className="chip st-info" style={{ marginRight: 4 }}>{c}</span>) : <span className="muted">None Assigned</span>}
                    {admin && <button className="icon-btn pen" title="Edit cohort" aria-label={`Edit cohort for ${m.name}`} onClick={() => setEditC({ id: m.id, cohort_ids: m.cohort_ids ?? [] })}><Icon name="Pencil" size={15} /></button>}</>
                )}</td>
                <td><span className={`chip ${m.is_active ? "st-ok" : "st-bad"}`}>{m.is_active ? "Active" : "Deactivated"}</span></td>
                {admin && <td><button className="btn small danger" onClick={() => setDel(m)}>Delete</button></td>}</tr>
            ))}</tbody></table></div></Panel>
        )}
      </Async>
      {del && (
        <Confirm title={`Delete ${del.name}?`} confirmLabel="Delete mentor" danger typeToConfirm={del.email} onClose={() => setDel(null)}
          onConfirm={async () => { const r = await api.del(`/admin/system-users/${del.id}`, { confirm_email: del.email }); setMsg(""); setDel(null); s.reload(); setOk(r.message); }}>
          <p>This permanently deletes the mentor's account. Their students are <strong>kept</strong> but will have no mentor until you assign a new one. Notes and feedback they wrote stay, with their name as text. This cannot be undone.</p>
        </Confirm>
      )}
    </>
  );
}

const when = (iso) => (iso ? iso.replace("T", " ") : "");

/** One follow-up message to every student of a batch. Each student sees it under their mentor messages. */
function BatchFollowUp({ cohort, onClose, onSent }) {
  const info = useFetch(`/cohorts/${cohort.id}/follow-ups`);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const n = info.data?.recipients_now ?? 0;

  const send = async () => {
    setBusy(true); setErr("");
    try {
      const r = await api.post(`/cohorts/${cohort.id}/follow-ups`, { message: text.trim() });
      onSent(`Follow-up sent to ${r.recipients} student${r.recipients === 1 ? "" : "s"} in ${cohort.name}.`);
    } catch (e) { setErr(e.message); setBusy(false); }
  };

  return (
    <Modal title={`Follow-up for ${cohort.name}`} onClose={onClose} wide>
      <div className="stack">
        {info.error ? <div className="state error" role="alert">{info.error}</div> : !info.data ? <p role="status">Loading…</p> : (
          <>
            <p className="muted">This message goes to <strong>{n} student{n === 1 ? "" : "s"}</strong> in this batch. Each student sees it under their mentor messages.</p>
            <label className="field"><span>Your follow-up</span>
              <textarea rows={5} maxLength={1500} autoFocus value={text} onChange={(e) => setText(e.target.value)} placeholder="For example: Please submit your project report by Friday and bring your questions to Monday's session." />
              <small className="muted">{text.length} / 1500</small></label>
            {err && <div className="state error" role="alert">{err}</div>}
            <div className="row-end"><button className="btn" onClick={onClose} disabled={busy}>Cancel</button>
              <button className="btn primary" onClick={send} disabled={busy || !text.trim() || n === 0}><Icon name="Send" size={15} /> {busy ? "Sending…" : `Send to ${n} student${n === 1 ? "" : "s"}`}</button></div>
            {info.data.items.length > 0 && (
              <>
                <h4>Sent before</h4>
                <ul className="fu-list">{info.data.items.map((f) => (
                  <li key={f.id}><div className="fu-main"><p>{f.message}</p><small className="muted">{when(f.created_at)} · sent to {f.recipients} student{f.recipients === 1 ? "" : "s"}</small></div></li>
                ))}</ul>
              </>
            )}
          </>
        )}
      </div>
    </Modal>
  );
}

/** Mentor: the cohorts they teach, with a way to send one follow-up to a whole batch. */
export function Cohorts() {
  const list = useFetch("/cohorts");
  const [target, setTarget] = useState(null);
  const [notice, setNotice] = useState("");
  return (
    <>
      <PageHead title="My Cohorts" sub="Cohorts that include students on your courses. Send a follow-up to a whole batch at once." />
      {notice && <div className="state ok" role="status">{notice}</div>}
      <Async state={list} empty={(d) => d.length === 0}>
        {(rows) => (
          <Panel title="Cohorts"><div className="table-wrap"><table><thead><tr><th>Cohort</th><th>Students</th><th>Courses</th><th>Status</th><th></th></tr></thead><tbody>
            {rows.map((c) => (
              <tr key={c.id}><td><strong>{c.name}</strong></td><td>{c.students}</td><td>{(c.courses ?? []).join(", ") || "–"}</td>
                <td><span className={`chip ${c.status === "active" ? "st-ok" : ""}`}>{c.status[0].toUpperCase() + c.status.slice(1)}</span></td>
                <td><button className="btn small" onClick={() => { setNotice(""); setTarget(c); }}><Icon name="Send" size={14} /> Send follow-up</button></td></tr>
            ))}</tbody></table></div></Panel>
        )}
      </Async>
      {target && <BatchFollowUp cohort={target} onClose={() => setTarget(null)} onSent={(m) => { setNotice(m); setTarget(null); }} />}
    </>
  );
}