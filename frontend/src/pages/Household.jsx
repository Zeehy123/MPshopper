import { useEffect, useState } from "react";
import { Copy, Share2, Trash2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useSync } from "../useSync";
import { changeHousehold } from "../sync";
import {
  createHousehold,
  dissolveHousehold,
  getHousehold,
  joinHousehold,
  leaveHousehold,
  newInviteCode,
  removeMember,
} from "../household";
import {
  formatInviteCode,
  inviteMessage,
  isCompleteInviteCode,
} from "../householdLogic";

export default function Household() {
  const { user } = useAuth();
  const { online } = useSync();
  const [info, setInfo] = useState({ loading: true, household: null, error: "" });
  const [reloadKey, setReloadKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ type: "", text: "" });
  const [name, setName] = useState("");
  const [code, setCode] = useState("");

  useEffect(() => {
    let live = true;
    getHousehold()
      .then((data) => live && setInfo({ loading: false, household: data.household, error: "" }))
      .catch((e) => live && setInfo((s) => ({ ...s, loading: false, error: e.message })));
    return () => {
      live = false;
    };
  }, [reloadKey]);

  const reload = () => setReloadKey((k) => k + 1);
  const { household } = info;

  // runs one action, with a busy state and the error shown if it fails
  async function run(action, doneText) {
    try {
      setBusy(true);
      setMessage({ type: "", text: "" });
      await action();
      if (doneText) setMessage({ type: "ok", text: doneText });
      reload();
    } catch (e) {
      setMessage({ type: "error", text: e.message });
    } finally {
      setBusy(false);
    }
  }

  const handleCreate = (e) => {
    e.preventDefault();
    run(async () => {
      await createHousehold(name.trim());
      setName("");
    }, "Household created. Share the code below with your family.");
  };

  function handleJoin(e) {
    e.preventDefault();
    const ok = window.confirm(
      "Join this household?\n\nThis device will switch to the household's shelf, cart, pantry and history. Your own data stays safe in your account, and comes back if you leave.",
    );
    if (!ok) return;
    run(async () => {
      await changeHousehold(() => joinHousehold(code), { reset: true });
      setCode("");
    }, "You joined the household. Its shelf and cart are now yours too.");
  }

  function handleLeave() {
    const ok = window.confirm(
      "Leave this household?\n\nThis device goes back to your own shelf, cart and history. The household keeps everything it already has.",
    );
    if (ok) run(() => changeHousehold(leaveHousehold, { reset: true }), "You left the household.");
  }

  function handleDissolve() {
    const ok = window.confirm(
      "Dissolve this household?\n\nEveryone else goes back to their own data and loses access to this shelf and cart. You keep everything.",
    );
    if (ok) run(() => changeHousehold(dissolveHousehold, { reset: false }), "Household dissolved.");
  }

  function handleNewCode() {
    const ok = window.confirm("Make a new invite code? The old one will stop working.");
    if (ok) run(newInviteCode, "New invite code ready.");
  }

  function handleRemove(member) {
    const ok = window.confirm(`Remove ${member.username} from the household?`);
    if (ok) run(() => removeMember(member.id), `${member.username} was removed.`);
  }

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(formatInviteCode(household.invite_code));
      setMessage({ type: "ok", text: "Code copied." });
    } catch {
      setMessage({ type: "error", text: "Could not copy. Select the code and copy it by hand." });
    }
  }

  async function shareCode() {
    try {
      await navigator.share({ text: inviteMessage(household.name, household.invite_code) });
    } catch {
      /* the person closed the share sheet */
    }
  }

  if (info.loading) return <p className="muted">Loading...</p>;

  return (
    <>
      <h1>Household</h1>
      <p className="muted">
        People in a household share one shelf, cart, pantry and shopping history. What one person
        changes shows up on everyone's phone after it syncs.
      </p>

      {!online && <p className="muted">You are offline. Reconnect to manage your household.</p>}
      {info.error && <p className="error">{info.error}</p>}
      {message.text && (
        <p className={message.type === "ok" ? "notice" : "error"} role="status">
          {message.text}
        </p>
      )}

      {!household && !info.error && (
        <>
          <form className="card form" onSubmit={handleCreate}>
            <h2>Start a household</h2>
            <label>
              Household name
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. The Okafors"
                maxLength={80}
              />
            </label>
            <p className="muted">Your current shelf and cart become the household's.</p>
            <div className="form-actions">
              <button type="submit" disabled={busy || !online || !name.trim()}>
                Create household
              </button>
            </div>
          </form>

          <form className="card form" onSubmit={handleJoin}>
            <h2>Join with a code</h2>
            <label>
              Invite code
              <input
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder="ABCD-2345"
                autoCapitalize="characters"
                autoComplete="off"
                spellCheck="false"
              />
            </label>
            <p className="muted">
              Joining switches this device to the household's shelf and cart. Your own data is kept
              safe in your account.
            </p>
            <div className="form-actions">
              <button type="submit" disabled={busy || !online || !isCompleteInviteCode(code)}>
                {busy ? "Joining..." : "Join household"}
              </button>
            </div>
          </form>
        </>
      )}

      {household && (
        <>
          <div className="card household-card">
            <h2>{household.name}</h2>
            <p className="muted">Share this code so family members can join.</p>
            <p className="household-code" aria-label="Invite code">
              {formatInviteCode(household.invite_code)}
            </p>
            <div className="household-actions">
              <button type="button" className="secondary" onClick={copyCode}>
                <Copy size={18} aria-hidden="true" /> Copy
              </button>
              {typeof navigator !== "undefined" && navigator.share && (
                <button type="button" className="secondary" onClick={shareCode}>
                  <Share2 size={18} aria-hidden="true" /> Share
                </button>
              )}
              {household.is_owner && (
                <button type="button" className="secondary" onClick={handleNewCode} disabled={busy || !online}>
                  New code
                </button>
              )}
            </div>
          </div>

          <div className="card">
            <h2>Members ({household.members.length})</h2>
            <ul className="member-list">
              {household.members.map((m) => (
                <li key={m.id}>
                  <span>
                    {m.username}
                    {m.id === user?.id && <span className="muted"> (you)</span>}
                    {m.is_owner && <span className="member-badge">Creator</span>}
                  </span>
                  {household.is_owner && !m.is_owner && (
                    <button
                      type="button"
                      className="icon-btn danger"
                      onClick={() => handleRemove(m)}
                      disabled={busy || !online}
                      aria-label={`Remove ${m.username}`}
                      title="Remove from household"
                    >
                      <Trash2 size={18} aria-hidden="true" />
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </div>

          <div className="card household-danger">
            {household.is_owner ? (
              <>
                <p className="muted">
                  Dissolving ends sharing for everyone. You keep the shelf, cart and history.
                </p>
                <button type="button" className="danger-btn" onClick={handleDissolve} disabled={busy || !online}>
                  Dissolve household
                </button>
              </>
            ) : (
              <>
                <p className="muted">Leaving takes this device back to your own shelf and cart.</p>
                <button type="button" className="danger-btn" onClick={handleLeave} disabled={busy || !online}>
                  Leave household
                </button>
              </>
            )}
          </div>
        </>
      )}
    </>
  );
}
