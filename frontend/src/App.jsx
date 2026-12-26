import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  Clock3,
  LayoutDashboard,
  Inbox,
  LockKeyhole,
  Mail,
  Menu,
  Moon,
  Send,
  ShieldCheck,
  Sparkles,
  Sun,
  UserRound,
  Users,
  UserCog,
  Activity,
  Plus,
  Pencil,
  Trash2,
  ToggleLeft,
  ToggleRight,
  X,
  Zap,
} from "lucide-react";


const API_BASE_URL = "https://mail-pilot-ai.onrender.com";

async function authRequest(path, body, method) {
  const requestMethod = method || (body ? "POST" : "GET");

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: requestMethod,
    credentials: "include",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.detail || `Request failed: ${response.status}`);
  }

  return data;
}

function AuthPage({ role }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const isAdmin = role === "admin";

  async function submit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      await authRequest(`/api/auth/login/${role}`, { username, password });
      window.location.hash = isAdmin ? "admin-dashboard" : "user-dashboard";
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-page">
      <a className="auth-brand" href="#home">
        <span className="brand-mark"><Mail size={21} /></span>
        <span>MAILPILOT <strong>AI</strong></span>
      </a>
      <div className="auth-card">
        <div className="auth-icon">{isAdmin ? <ShieldCheck size={24} /> : <UserRound size={24} />}</div>
        <span className="section-kicker">{isAdmin ? "Administrator access" : "User workspace"}</span>
        <h1>{isAdmin ? "Admin Login" : "Welcome back"}</h1>
        <p>{isAdmin ? "Sign in to manage MailPilot AI." : "Sign in to manage your assigned email accounts."}</p>
        <form onSubmit={submit}>
          <label>
            Username
            <input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" required />
          </label>
          <label>
            Password
            <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" required />
          </label>
          {error && <div className="auth-error">{error}</div>}
          <button className="button button-primary auth-submit" type="submit" disabled={loading}>
            {loading ? "Signing in..." : "Login"} <ArrowRight size={17} />
          </button>
        </form>
        <a className="back-link" href="#home">Back to home</a>
      </div>
    </main>
  );
}

function AdminConsole() {
  const [session, setSession] = useState(null);
  const [error, setError] = useState("");
  const [section, setSection] = useState("overview");
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [admins, setAdmins] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [monitorStatus, setMonitorStatus] = useState({});
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({});
  const [saving, setSaving] = useState(false);

  async function loadData() {
    try {
      const [dashboard, userList, adminList, accountList, monitoring] = await Promise.all([
        authRequest("/api/admin/dashboard"),
        authRequest("/api/admin/users"),
        authRequest("/api/admin/admins"),
        authRequest("/api/admin/email-accounts"),
        authRequest("/api/admin/monitoring/status"),
      ]);
      setStats(dashboard);
      setUsers(userList);
      setAdmins(adminList);
      setAccounts(accountList);
      setMonitorStatus(monitoring.workers || {});
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    authRequest("/api/auth/me")
      .then((value) => {
        if (value.role !== "admin") {
          window.location.hash = "admin-login";
          return;
        }
        setSession(value);
        loadData();
      })
      .catch(() => {
        setError("Your session has expired.");
        window.location.hash = "admin-login";
      });
  }, []);

  async function logout() {
    await authRequest("/api/auth/logout", {});
    window.location.hash = "home";
  }

  function openCreate(type) {
    if (type === "accounts") {
      setForm({
        name: "", email_address: "", provider: "Gmail",
        imap_server: "imap.gmail.com", imap_port: 993,
        smtp_server: "smtp.gmail.com", smtp_port: 587,
        username: "", credential: "", assigned_user_ids: [], active: true,
      });
    } else {
      setForm(type === "users"
        ? { full_name: "", username: "", password: "", email: "", contact: "", assigned_account_ids: [], active: true }
        : { full_name: "", username: "", password: "", active: true });
    }
    setModal({ type, mode: "create", item: null });
  }

  function openEdit(type, item) {
    if (type === "accounts") {
      setForm({
        name: item.name,
        email_address: item.email_address,
        provider: item.provider,
        imap_server: item.imap_server,
        imap_port: item.imap_port,
        smtp_server: item.smtp_server,
        smtp_port: item.smtp_port,
        username: item.username,
        credential: "",
        assigned_user_ids: item.assigned_user_ids || [],
        active: item.active,
      });
    } else {
      setForm({
        full_name: item.full_name,
        username: item.username,
        email: item.email || "",
        contact: item.contact || "",
        assigned_account_ids: item.assigned_account_ids || [],
        active: item.active,
        password: "",
      });
    }
    setModal({ type, mode: "edit", item });
  }

  async function saveItem(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const root = modal.type === "users" ? "users" : modal.type === "admins" ? "admins" : "email-accounts";
      const payload = { ...form };
      if (!payload.password) delete payload.password;
      if (modal.type === "accounts" && !payload.credential) delete payload.credential;
      if (modal.mode === "create") {
        await authRequest(`/api/admin/${root}`, payload, "POST");
      } else {
        await authRequest(`/api/admin/${root}/${modal.item.id}`, payload, "PATCH");
      }
      setModal(null);
      await loadData();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function toggleItem(type, item) {
    setError("");
    try {
      const root = type === "users" ? "users" : type === "admins" ? "admins" : "email-accounts";
      await authRequest(`/api/admin/${root}/${item.id}`, { active: !item.active }, "PATCH");
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function deleteItem(type, item) {
    if (!window.confirm(`Delete ${type === "users" ? "user" : "administrator"} "${item.username}"?`)) return;
    setError("");
    try {
      const root = type === "users" ? "users" : type === "admins" ? "admins" : "email-accounts";
      await authRequest(`/api/admin/${root}/${item.id}`, {}, "DELETE");
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function testConnection(accountId, protocol) {
    setError("");
    try {
      const result = await authRequest(`/api/admin/email-accounts/${accountId}/test-${protocol}`, {}, "POST");
      setError(result.message);
    } catch (err) {
      setError(err.message);
    }
  }

  async function controlMonitoring(accountId, action) {
    setError("");
    try {
      await authRequest(`/api/admin/monitoring/${accountId}/${action}`, {}, "POST");
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  const navItems = [
    { id: "overview", label: "Admin Dashboard", icon: LayoutDashboard },
    { id: "users", label: "User Management", icon: Users },
    { id: "admins", label: "Admin Management", icon: UserCog },
    { id: "accounts", label: "Email Accounts", icon: Mail },
    { id: "monitoring", label: "Monitoring Status", icon: Activity },
  ];

  return (
    <main className="admin-shell">
      <aside className="admin-sidebar">
        <a className="brand admin-brand" href="#admin-dashboard">
          <span className="brand-mark"><Mail size={21} /></span>
          <span>MAILPILOT <strong>AI</strong></span>
        </a>
        <nav>
          {navItems.map(({ id, label, icon: Icon }) => (
            <button className={section === id ? "active" : ""} type="button" key={id} onClick={() => setSection(id)}>
              <Icon size={18} /> {label}
            </button>
          ))}
        </nav>
        <button className="admin-logout" type="button" onClick={logout}><LockKeyhole size={17} /> Logout</button>
      </aside>

      <section className="admin-content">
        <header className="admin-header">
          <div>
            <span className="section-kicker">Admin Console</span>
            <h1>{section === "overview" ? `Welcome, ${session?.full_name || "Administrator"}` : navItems.find((item) => item.id === section)?.label}</h1>
          </div>
          <div className="admin-avatar">{(session?.full_name || "A").charAt(0).toUpperCase()}</div>
        </header>
        {error && <div className="auth-error admin-error">{error}</div>}

        {section === "overview" && (
          <>
            <div className="stat-grid">
              {[
                ["Registered users", stats?.total_users ?? 0, Users],
                ["Administrators", stats?.total_admins ?? 0, UserCog],
                ["Email accounts", stats?.total_email_accounts ?? 0, Mail],
                ["Emails received", stats?.total_emails ?? 0, Inbox],
                ["AI replies", stats?.total_replies ?? 0, Sparkles],
                ["Pending approvals", stats?.pending_approvals ?? 0, ShieldCheck],
                ["Sent emails", stats?.sent_emails ?? 0, Send],
                ["Recent activities", stats?.recent_activity?.length ?? 0, Activity],
              ].map(([label, value, Icon]) => (
                <article className="stat-card" key={label}><div><Icon size={18} /></div><strong>{value}</strong><span>{label}</span></article>
              ))}
            </div>
            <section className="admin-panel">
              <div className="panel-heading"><div><h2>Recent Activity</h2><p>Latest administrator actions</p></div></div>
              {stats?.recent_activity?.length ? (
                <div className="activity-list">
                  {stats.recent_activity.map((item) => (
                    <div className="activity-row" key={item.id}>
                      <span className="activity-icon"><Activity size={15} /></span>
                      <div><strong>{item.action}</strong><p>{item.details}</p></div>
                      <time>{item.created_at?.replace("T", " ").slice(0, 19)}</time>
                    </div>
                  ))}
                </div>
              ) : <div className="empty-state"><Activity size={24} /><p>No activity recorded yet.</p></div>}
            </section>
          </>
        )}

        {section === "users" && (
          <section className="admin-panel">
            <div className="panel-heading">
              <div><h2>Registered Users</h2><p>{users.length} account{users.length === 1 ? "" : "s"}</p></div>
              <button className="button button-primary" type="button" onClick={() => openCreate("users")}><Plus size={16} /> Add User</button>
            </div>
            <div className="data-table">
              <div className="table-row table-head"><span>Name</span><span>Username</span><span>Status</span><span>Actions</span></div>
              {users.map((item) => (
                <div className="table-row" key={item.id}>
                  <span><strong>{item.full_name}</strong><small>{item.email || "No email"}</small></span>
                  <span>{item.username}</span>
                  <span><i className={item.active ? "status-active" : "status-inactive"} />{item.active ? "Active" : "Inactive"}</span>
                  <span className="row-actions">
                    <button type="button" title="Edit" onClick={() => openEdit("users", item)}><Pencil size={15} /></button>
                    <button type="button" title={item.active ? "Deactivate" : "Activate"} onClick={() => toggleItem("users", item)}>{item.active ? <ToggleRight size={17} /> : <ToggleLeft size={17} />}</button>
                    <button type="button" title="Delete" onClick={() => deleteItem("users", item)}><Trash2 size={15} /></button>
                  </span>
                </div>
              ))}
              {!users.length && <div className="empty-state"><Users size={24} /><p>No users have been created.</p></div>}
            </div>
          </section>
        )}

        {section === "accounts" && (
          <section className="admin-panel">
            <div className="panel-heading">
              <div><h2>Email Accounts</h2><p>{accounts.length} configured account{accounts.length === 1 ? "" : "s"}</p></div>
              <button className="button button-primary" type="button" onClick={() => openCreate("accounts")}><Plus size={16} /> Add Email Account</button>
            </div>
            <div className="data-table">
              <div className="table-row account-table table-head"><span>Account</span><span>Servers</span><span>Assigned Users</span><span>Status</span><span>Actions</span></div>
              {accounts.map((item) => (
                <div className="table-row account-table" key={item.id}>
                  <span><strong>{item.name}</strong><small>{item.email_address}</small></span>
                  <span><strong>{item.provider}</strong><small>{item.imap_server}:{item.imap_port}</small></span>
                  <span>{item.assigned_user_ids?.length || 0} assigned</span>
                  <span><i className={item.active ? "status-active" : "status-inactive"} />{item.active ? "Monitoring" : "Disabled"}</span>
                  <span className="row-actions">
                    <button type="button" title="Edit" onClick={() => openEdit("accounts", item)}><Pencil size={15} /></button>
                    <button type="button" title="Test IMAP" onClick={() => testConnection(item.id, "imap")}>I</button>
                    <button type="button" title="Test SMTP" onClick={() => testConnection(item.id, "smtp")}>S</button>
                    <button type="button" title={item.active ? "Disable" : "Enable"} onClick={() => toggleItem("accounts", item)}>{item.active ? <ToggleRight size={17} /> : <ToggleLeft size={17} />}</button>
                    <button type="button" title="Delete" onClick={() => deleteItem("accounts", item)}><Trash2 size={15} /></button>
                  </span>
                </div>
              ))}
              {!accounts.length && <div className="empty-state"><Mail size={24} /><p>No email accounts have been configured.</p></div>}
            </div>
          </section>
        )}

        {section === "monitoring" && (
          <section className="admin-panel">
            <div className="panel-heading">
              <div><h2>Email Monitoring Status</h2><p>{accounts.length} configured account{accounts.length === 1 ? "" : "s"}</p></div>
            </div>
            <div className="data-table">
              <div className="table-row monitor-table table-head"><span>Account</span><span>Worker</span><span>Last Sync</span><span>Processed</span><span>Actions</span></div>
              {accounts.map((item) => {
                const status = monitorStatus[item.id] || {};
                return (
                  <div className="table-row monitor-table" key={item.id}>
                    <span><strong>{item.name}</strong><small>{item.email_address}</small></span>
                    <span><i className={status.running ? "status-active" : "status-inactive"} />{status.monitoring_status || item.monitoring_status || "Not started"}{status.last_error && <small>{status.last_error}</small>}</span>
                    <span>{status.last_sync ? status.last_sync.replace("T", " ").slice(0, 19) : "Never"}</span>
                    <span>{status.processed_count ?? 0} emails</span>
                    <span className="row-actions">
                      <button type="button" title="Start" onClick={() => controlMonitoring(item.id, "start")}>Start</button>
                      <button type="button" title="Stop" onClick={() => controlMonitoring(item.id, "stop")}>Stop</button>
                      <button type="button" title="Restart" onClick={() => controlMonitoring(item.id, "restart")}>Restart</button>
                    </span>
                  </div>
                );
              })}
              {!accounts.length && <div className="empty-state"><Activity size={24} /><p>No monitoring workers are configured.</p></div>}
            </div>
          </section>
        )}

        {section === "admins" && (
          <section className="admin-panel">
            <div className="panel-heading">
              <div><h2>Administrator Accounts</h2><p>{admins.length} administrator{admins.length === 1 ? "" : "s"}</p></div>
              <button className="button button-primary" type="button" onClick={() => openCreate("admins")}><Plus size={16} /> Add Admin</button>
            </div>
            <div className="data-table">
              <div className="table-row table-head"><span>Name</span><span>Username</span><span>Status</span><span>Actions</span></div>
              {admins.map((item) => (
                <div className="table-row" key={item.id}>
                  <span><strong>{item.full_name}</strong></span><span>{item.username}</span>
                  <span><i className={item.active ? "status-active" : "status-inactive"} />{item.active ? "Active" : "Inactive"}</span>
                  <span className="row-actions">
                    <button type="button" title="Edit" onClick={() => openEdit("admins", item)}><Pencil size={15} /></button>
                    <button type="button" title={item.active ? "Deactivate" : "Activate"} onClick={() => toggleItem("admins", item)}>{item.active ? <ToggleRight size={17} /> : <ToggleLeft size={17} />}</button>
                    <button type="button" title="Delete" onClick={() => deleteItem("admins", item)}><Trash2 size={15} /></button>
                  </span>
                </div>
              ))}
            </div>
          </section>
        )}
      </section>

      {modal && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setModal(null)}>
          <form className="admin-modal" onSubmit={saveItem}>
            <div className="modal-heading">
              <div><span className="section-kicker">{modal.type === "accounts" ? "Email account" : modal.type === "users" ? "User account" : "Administrator account"}</span><h2>{modal.mode === "create" ? "Create" : "Edit"} {modal.type === "accounts" ? "Email Account" : modal.type === "users" ? "User" : "Administrator"}</h2></div>
              <button type="button" onClick={() => setModal(null)}><X size={18} /></button>
            </div>
            {modal.type === "accounts" ? <>
              <label>Account name<input value={form.name || ""} onChange={(event) => setForm({ ...form, name: event.target.value })} required /></label>
              <label>Email address<input type="email" value={form.email_address || ""} onChange={(event) => {
                const emailAddress = event.target.value;
                setForm((current) => ({
                  ...current,
                  email_address: emailAddress,
                  username: (current.provider || "Gmail") === "Gmail" ? emailAddress : current.username,
                }));
              }} required /></label>
              <label>Email provider<select value={form.provider || "Gmail"} onChange={(event) => {
                const provider = event.target.value;
                setForm((current) => {
                  const presets = {
                    Gmail: {
                      imap_server: "imap.gmail.com",
                      imap_port: 993,
                      smtp_server: "smtp.gmail.com",
                      smtp_port: 587,
                    },
                    Outlook: {
                      imap_server: "outlook.office365.com",
                      imap_port: 993,
                      smtp_server: "smtp.office365.com",
                      smtp_port: 587,
                    },
                  };
                  const preset = presets[provider];
                  return {
                    ...current,
                    provider,
                    ...(preset || {}),
                    username: provider === "Gmail" ? (current.email_address || current.username) : current.username,
                  };
                });
              }}><option>Gmail</option><option>Outlook</option><option>Custom</option></select></label>
              <div className="form-two-columns">
                <label>IMAP server<input value={form.imap_server || ""} onChange={(event) => setForm({ ...form, imap_server: event.target.value })} required /></label>
                <label>IMAP port<input type="number" value={form.imap_port || 993} onChange={(event) => setForm({ ...form, imap_port: Number(event.target.value) })} required /></label>
              </div>
              <div className="form-two-columns">
                <label>SMTP server<input value={form.smtp_server || ""} onChange={(event) => setForm({ ...form, smtp_server: event.target.value })} required /></label>
                <label>SMTP port<input type="number" value={form.smtp_port || 587} onChange={(event) => setForm({ ...form, smtp_port: Number(event.target.value) })} required /></label>
              </div>
              <label>Email username<input value={form.username || ""} onChange={(event) => setForm({ ...form, username: event.target.value })} required /></label>
              <label>{modal.mode === "create" ? "App password / credential" : "New app password (optional)"}<input type="password" value={form.credential || ""} onChange={(event) => setForm({ ...form, credential: event.target.value })} required={modal.mode === "create"} /></label>
              <label>Assigned users
                <select multiple value={form.assigned_user_ids || []} onChange={(event) => setForm({ ...form, assigned_user_ids: Array.from(event.target.selectedOptions, (option) => option.value) })}>
                  {users.map((item) => <option value={item.id} key={item.id}>{item.full_name} ({item.username})</option>)}
                </select>
              </label>
            </> : <>
              <label>Full name<input value={form.full_name || ""} onChange={(event) => setForm({ ...form, full_name: event.target.value })} required /></label>
              <label>Username<input value={form.username || ""} onChange={(event) => setForm({ ...form, username: event.target.value })} minLength={3} required /></label>
            {modal.type === "users" && <>
              <label>Email address<input type="email" value={form.email || ""} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
              <label>Contact<input value={form.contact || ""} onChange={(event) => setForm({ ...form, contact: event.target.value })} /></label>
              <label>Assigned email accounts
                <select multiple value={form.assigned_account_ids || []} onChange={(event) => setForm({ ...form, assigned_account_ids: Array.from(event.target.selectedOptions, (option) => option.value) })}>
                  {accounts.map((item) => <option value={item.id} key={item.id}>{item.name} ({item.email_address})</option>)}
                </select>
              </label>
            </>}
            <label>{modal.mode === "create" ? "Password" : "New password (optional)"}<input type="password" value={form.password || ""} onChange={(event) => setForm({ ...form, password: event.target.value })} minLength={modal.mode === "create" ? 8 : 0} required={modal.mode === "create"} /></label>
            </>}
            <label className="check-label"><input type="checkbox" checked={form.active !== false} onChange={(event) => setForm({ ...form, active: event.target.checked })} /> Active account</label>
            <div className="modal-actions"><button type="button" className="button button-secondary" onClick={() => setModal(null)}>Cancel</button><button type="submit" className="button button-primary" disabled={saving}>{saving ? "Saving..." : "Save"}</button></div>
          </form>
        </div>
      )}
    </main>
  );
}

function Dashboard({ role }) {
  const [session, setSession] = useState(null);
  const [emails, setEmails] = useState([]);
  const [replies, setReplies] = useState([]);
  const [selectedEmail, setSelectedEmail] = useState(null);
  const [selectedReply, setSelectedReply] = useState(null);
  const [editedBody, setEditedBody] = useState("");
  const [tone, setTone] = useState("Professional");
  const [context, setContext] = useState("");
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [loadingReply, setLoadingReply] = useState(false);
  const [dashboardStats, setDashboardStats] = useState(null);
  const [workspaceSection, setWorkspaceSection] = useState("Dashboard");

  async function loadWorkspace() {
    try {
      const [emailList, replyList, dashboard] = await Promise.all([
        authRequest(`/api/emails${search ? `?search=${encodeURIComponent(search)}` : ""}`),
        authRequest("/api/replies"),
        authRequest("/api/dashboard/user"),
      ]);
      setEmails(emailList);
      setReplies(replyList);
      setDashboardStats(dashboard);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    authRequest("/api/auth/me")
      .then((value) => {
        if (value.role !== "user") {
          window.location.hash = "admin-dashboard";
          return;
        }
        setSession(value);
        loadWorkspace();
      })
      .catch(() => {
        window.location.hash = "user-login";
      });
  }, []);

  useEffect(() => {
    const intervalId = window.setInterval(() => {
      authRequest("/api/emails")
        .then((emailList) => setEmails(emailList))
        .catch((err) => setError(err.message));
    }, 30000);
    return () => window.clearInterval(intervalId);
  }, []);

  async function openEmail(email) {
    setError("");
    try {
      const detail = await authRequest(`/api/emails/${email.id}`);
      await authRequest(`/api/emails/${email.id}/read`, {}, "PATCH");
      setSelectedEmail(detail);
      const reply = replies.find((item) => item.email_id === email.id);
      setSelectedReply(reply || null);
      setEditedBody(reply?.body || "");
      setTone(reply?.tone || "Professional");
    } catch (err) {
      setError(err.message);
    }
  }

  async function deleteEmail(email) {
    if (!window.confirm(`Delete email "${email.subject || "(no subject)"}"?`)) return;
    setError("");
    try {
      await authRequest(`/api/emails/${email.id}`, null, "DELETE");
      setEmails((current) => current.filter((item) => item.id !== email.id));
      setReplies((current) => current.filter((item) => item.email_id !== email.id));
      if (selectedEmail?.id === email.id) {
        setSelectedEmail(null);
        setSelectedReply(null);
        setEditedBody("");
      }
      await loadWorkspace();
    } catch (err) {
      setError(err.message);
    }
  }

  async function deleteAllEmails() {
    if (!emails.length) return;
    if (!window.confirm(`Delete all ${emails.length} email${emails.length === 1 ? "" : "s"} from your inbox?`)) return;
    setError("");
    try {
      await authRequest(`/api/emails${search ? `?search=${encodeURIComponent(search)}` : ""}`, null, "DELETE");
      setEmails([]);
      setReplies([]);
      setSelectedEmail(null);
      setSelectedReply(null);
      setEditedBody("");
      await loadWorkspace();
    } catch (err) {
      setError(err.message);
    }
  }

  async function generateReply() {
    if (!selectedEmail) return;
    setLoadingReply(true);
    setError("");
    try {
      const reply = await authRequest(
        `/api/ai/emails/${selectedEmail.id}/generate`,
        { tone, additional_context: context },
        "POST",
      );
      setSelectedReply(reply);
      setEditedBody(reply.body);
      setReplies((current) => [reply, ...current.filter((item) => item.email_id !== selectedEmail.id)]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingReply(false);
    }
  }

  async function saveReply() {
    if (!selectedReply) return;
    setError("");
    try {
      const saved = await authRequest(
        `/api/replies/${selectedReply.id}`,
        { body: editedBody, subject: selectedReply.subject, tone },
        "PATCH",
      );
      setSelectedReply(saved);
      setReplies((current) => current.map((item) => item.id === saved.id ? saved : item));
    } catch (err) {
      setError(err.message);
    }
  }

  async function regenerateReply() {
    if (!selectedReply) return;
    setLoadingReply(true);
    setError("");
    try {
      const regenerated = await authRequest(
        `/api/replies/${selectedReply.id}/regenerate`,
        { tone, additional_context: context },
        "POST",
      );
      setSelectedReply(regenerated);
      setEditedBody(regenerated.body);
      setReplies((current) => current.map((item) => item.id === regenerated.id ? regenerated : item));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingReply(false);
    }
  }

  async function approveReply() {
    if (!selectedReply) return;
    setError("");
    try {
      await saveReply();
      const approved = await authRequest(
        `/api/replies/${selectedReply.id}/approve`,
        {},
        "POST",
      );
      setSelectedReply(approved);
      setReplies((current) => current.map((item) => item.id === approved.id ? approved : item));
    } catch (err) {
      setError(err.message);
    }
  }

  async function sendReply() {
    if (!selectedReply) return;
    setLoadingReply(true);
    setError("");
    try {
      const sent = await authRequest(
        `/api/replies/${selectedReply.id}/send`,
        {},
        "POST",
      );
      setSelectedReply(sent);
      setReplies((current) => current.map((item) => item.id === sent.id ? sent : item));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingReply(false);
    }
  }

  async function logout() {
    await authRequest("/api/auth/logout", {});
    window.location.hash = "home";
  }
  return (
    <main className="user-shell">
      <aside className="user-sidebar">
        <a className="brand admin-brand" href="#user-dashboard">
          <span className="brand-mark"><Mail size={21} /></span>
          <span>MAILPILOT <strong>AI</strong></span>
        </a>
        <nav>
          <button className={workspaceSection === "Dashboard" ? "active" : ""} type="button" onClick={() => setWorkspaceSection("Dashboard")}><LayoutDashboard size={18} /> Dashboard</button>
          <button className={workspaceSection === "Inbox" ? "active" : ""} type="button" onClick={() => setWorkspaceSection("Inbox")}><Inbox size={18} /> Inbox</button>
          <button className={workspaceSection === "Replies" ? "active" : ""} type="button" onClick={() => setWorkspaceSection("Replies")}><Sparkles size={18} /> AI Generated Replies</button>
          <button className={workspaceSection === "Pending" ? "active" : ""} type="button" onClick={() => setWorkspaceSection("Pending")}><ShieldCheck size={18} /> Pending Approvals</button>
          <button className={workspaceSection === "Sent" ? "active" : ""} type="button" onClick={() => setWorkspaceSection("Sent")}><Send size={18} /> Sent Emails</button>
        </nav>
        <button className="admin-logout" type="button" onClick={logout}><LockKeyhole size={17} /> Logout</button>
      </aside>

      <section className="user-content">
        <header className="admin-header">
          <div><span className="section-kicker">User Workspace</span><h1>{session ? `Welcome, ${session.full_name}` : "Loading..."}</h1></div>
          <div className="admin-avatar">{(session?.full_name || "U").charAt(0).toUpperCase()}</div>
        </header>
        {error && <div className="auth-error admin-error">{error}</div>}

        {workspaceSection === "Dashboard" && (
          <div className="stat-grid user-stat-grid">
            {[
              ["Total emails", dashboardStats?.total_emails ?? 0, Inbox],
              ["Unread", dashboardStats?.unread_emails ?? 0, Mail],
              ["AI replies", dashboardStats?.replies_generated ?? 0, Sparkles],
              ["Pending", dashboardStats?.pending_approvals ?? 0, ShieldCheck],
              ["Sent", dashboardStats?.sent_replies ?? 0, Send],
              ["Failed", dashboardStats?.failed_replies ?? 0, Activity],
            ].map(([label, value, Icon]) => (
              <article className="stat-card" key={label}>
                <div><Icon size={18} /></div>
                <strong>{value}</strong>
                <span>{label}</span>
              </article>
            ))}
          </div>
        )}

        {(workspaceSection === "Replies" || workspaceSection === "Pending" || workspaceSection === "Sent") && (
          <section className="admin-panel reply-history">
            <div className="panel-heading">
              <div>
                <h2>{workspaceSection === "Replies" ? "AI Generated Replies" : workspaceSection === "Pending" ? "Pending Approvals" : "Sent Emails"}</h2>
                <p>Reply workflow history</p>
              </div>
            </div>
            {replies
              .filter((item) =>
                workspaceSection === "Replies" ||
                (workspaceSection === "Pending" && (item.status === "Pending Approval" || item.status === "Reply Generated")) ||
                (workspaceSection === "Sent" && item.status === "Sent")
              )
              .map((item) => (
                <button
                  className="activity-row history-row-button"
                  type="button"
                  key={item.id}
                  onClick={() => {
                    const sourceEmail = emails.find((email) => email.id === item.email_id);
                    if (sourceEmail) openEmail(sourceEmail);
                    setWorkspaceSection("Inbox");
                  }}
                >
                  <span className="activity-icon"><Sparkles size={15} /></span>
                  <div><strong>{item.subject}</strong><p>{item.status}</p></div>
                  <time>{item.created_at?.replace("T", " ").slice(0, 19)}</time>
                </button>
              ))}
            {!replies.length && <div className="empty-state"><Sparkles size={24} /><p>No reply history yet.</p></div>}
          </section>
        )}

        <div className="user-toolbar">
          <label className="search-box"><input value={search} onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => event.key === "Enter" && loadWorkspace()} placeholder="Search sender, subject, or content" /></label>
          <button className="button button-secondary" type="button" onClick={loadWorkspace}>Search</button>
        </div>

        {(workspaceSection === "Dashboard" || workspaceSection === "Inbox") && (
        <div className="mail-workspace">
          <section className="mail-list">
            <div className="panel-heading">
              <div><h2>Inbox</h2><p>{emails.length} email{emails.length === 1 ? "" : "s"}</p></div>
              {emails.length > 0 && (
                <button className="mail-delete-button delete-all-button" type="button" onClick={deleteAllEmails} title="Delete all emails" aria-label="Delete all emails">
                  <Trash2 size={16} />
                  <span>Delete all</span>
                </button>
              )}
            </div>
            {emails.map((email) => (
              <div className={selectedEmail?.id === email.id ? "mail-row-shell active" : "mail-row-shell"} key={email.id}>
                <button className="mail-row-open" type="button" onClick={() => openEmail(email)}>
                  <span className="sender-avatar">{(email.sender_name || "U").charAt(0).toUpperCase()}</span>
                  <span><strong>{email.sender_name}</strong><b>{email.subject}</b><small>{email.body?.slice(0, 100)}</small></span>
                </button>
                <button className="mail-delete-button" type="button" onClick={() => deleteEmail(email)} title="Delete email" aria-label={`Delete email ${email.subject || ""}`}>
                  <Trash2 size={15} />
                </button>
              </div>
            ))}
            {!emails.length && <div className="empty-state"><Inbox size={24} /><p>No received emails are available.</p></div>}
          </section>

          <section className="reply-panel">
            {selectedEmail ? (
              <>
                <div className="panel-heading">
                  <div><h2>{selectedEmail.subject}</h2><p>{selectedEmail.sender_name} · {selectedEmail.sender_email}</p></div>
                  <button className="mail-delete-button detail-delete-button" type="button" onClick={() => deleteEmail(selectedEmail)} title="Delete email" aria-label="Delete selected email">
                    <Trash2 size={16} />
                    <span>Delete</span>
                  </button>
                </div>
                <div className="email-detail">
                  <div className="email-meta">
                    <span>From</span><strong>{selectedEmail.sender_name} &lt;{selectedEmail.sender_email}&gt;</strong>
                    <span>Received</span><strong>{selectedEmail.received_at || selectedEmail.received_at_local || "Unknown"}</strong>
                  </div>
                  <div className="email-body">{selectedEmail.body}</div>
                </div>

                <div className="reply-editor">
                  <div className="reply-controls">
                    <label>Tone
                      <select value={tone} onChange={(event) => setTone(event.target.value)}>
                        <option>Professional</option><option>Formal</option><option>Friendly</option><option>Concise</option><option>Appreciative</option>
                      </select>
                    </label>
                    <label>Additional context
                      <input value={context} onChange={(event) => setContext(event.target.value)} placeholder="Optional approved details" />
                    </label>
                  </div>

                  {selectedReply ? (
                    <>
                      <div className="reply-status"><ShieldCheck size={14} /> {selectedReply.status}</div>
                      <textarea value={editedBody} onChange={(event) => setEditedBody(event.target.value)} aria-label="Generated reply" />
                      <div className="reply-actions">
                        <button className="button button-secondary" type="button" onClick={regenerateReply} disabled={loadingReply}>{loadingReply ? "Regenerating..." : "Regenerate"}</button>
                        <button className="button button-primary" type="button" onClick={saveReply}>Save Reply</button>
                        {selectedReply.status !== "Approved" && selectedReply.status !== "Sent" && (
                          <button className="button button-primary" type="button" onClick={approveReply}>Approve Reply</button>
                        )}
                        {selectedReply.status === "Approved" && (
                          <button className="button button-primary" type="button" onClick={sendReply} disabled={loadingReply}>
                            {loadingReply ? "Sending..." : "Send Email"} <Send size={16} />
                          </button>
                        )}
                        {selectedReply.status === "Failed" && (
                          <button className="button button-primary" type="button" onClick={approveReply}>Approve Retry</button>
                        )}
                        {selectedReply.status === "Sent" && (
                          <span className="sent-confirmation"><CheckCircle2 size={15} /> Sent successfully</span>
                        )}
                      </div>
                    </>
                  ) : (
                    <button className="button button-primary" type="button" onClick={generateReply} disabled={loadingReply}>{loadingReply ? "Generating..." : "Generate AI Reply"} <Sparkles size={16} /></button>
                  )}
                </div>
              </>
            ) : (
              <div className="empty-state"><Mail size={24} /><p>Select an email to review and generate a reply.</p></div>
            )}
          </section>
        </div>
        )}
      </section>
    </main>
  );
}

const features = [
  {
    icon: Inbox,
    title: "Smart Email Monitoring",
    text: "Monitor every assigned account continuously and detect new messages as they arrive.",
  },
  {
    icon: BrainCircuit,
    title: "AI-Powered Email Analysis",
    text: "Understand the sender's intent, questions, deadlines, and the context that matters.",
  },
  {
    icon: Sparkles,
    title: "Intelligent Reply Generation",
    text: "Create clear, professional responses using a private local AI model.",
  },
  {
    icon: ShieldCheck,
    title: "Human Approval Workflow",
    text: "Review every generated reply. Emails are sent only after your explicit approval.",
  },
  {
    icon: LockKeyhole,
    title: "Secure Email Management",
    text: "Protect credentials, enforce role permissions, and maintain a complete audit trail.",
  },
  {
    icon: UserRound,
    title: "Multiple Email Account Support",
    text: "Connect and switch between multiple accounts assigned by your administrator.",
  },
];

const workflow = [
  { icon: Mail, title: "New Email Arrives", text: "A configured inbox receives a message." },
  { icon: BrainCircuit, title: "AI Analyzes Email", text: "Intent and important details are extracted locally." },
  { icon: Sparkles, title: "Reply Generated", text: "A contextual, editable reply is prepared." },
  { icon: ShieldCheck, title: "Human Approval", text: "You review, edit, and approve the response." },
  { icon: Send, title: "Send Email", text: "The approved message is sent through SMTP." },
];

function ContactModal({ onClose }) {
  const [email, setEmail] = useState("");
  const [description, setDescription] = useState("");

  function submit(event) {
    event.preventDefault();
    const subject = encodeURIComponent("MailPilot AI - Contact Request");
    const body = encodeURIComponent(`From: ${email}\n\n${description}`);
    window.location.href = `mailto:pranitvichare913@gmail.com?subject=${subject}&body=${body}`;
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <form className="admin-modal contact-modal" onSubmit={submit}>
        <div className="modal-heading">
          <div><span className="section-kicker">Get in touch</span><h2>Contact Us</h2></div>
          <button type="button" onClick={onClose} aria-label="Close contact form"><X size={18} /></button>
        </div>
        <label>
          Enter your email
          <textarea className="contact-email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" rows={2} required />
        </label>
        <label>
          Description
          <textarea value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Describe your question or issue..." rows={6} required />
        </label>
        <div className="modal-actions">
          <button type="button" className="button button-secondary" onClick={onClose}>Cancel</button>
          <button type="submit" className="button button-primary"><Send size={16} /> Send Message</button>
        </div>
      </form>
    </div>
  );
}

export default function App() {
  const [theme, setTheme] = useState(
    () => localStorage.getItem("mailpilot-theme") || "dark",
  );
  const [menuOpen, setMenuOpen] = useState(false);
  const [contactOpen, setContactOpen] = useState(false);
  const [route, setRoute] = useState(window.location.hash.slice(1) || "home");

  useEffect(() => {
    const updateRoute = () => {
      const nextRoute = window.location.hash.slice(1) || "home";
      setRoute(nextRoute);
      if (
        nextRoute === "user-login" ||
        nextRoute === "admin-login" ||
        nextRoute === "user-dashboard" ||
        nextRoute === "admin-dashboard"
      ) {
        window.requestAnimationFrame(() => window.scrollTo({ top: 0, left: 0, behavior: "auto" }));
      }
    };
    updateRoute();
    window.addEventListener("hashchange", updateRoute);
    return () => window.removeEventListener("hashchange", updateRoute);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("mailpilot-theme", theme);
  }, [theme]);

  const closeMenu = () => setMenuOpen(false);

  if (route === "user-login") return <AuthPage role="user" />;
  if (route === "admin-login") return <AuthPage role="admin" />;
  if (route === "user-dashboard") return <Dashboard role="user" />;
  if (route === "admin-dashboard") return <AdminConsole />;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="nav-container">
          <a className="brand" href="#home" aria-label="MailPilot AI home" onClick={closeMenu}>
            <span className="brand-mark"><Mail size={21} strokeWidth={2.4} /></span>
            <span>MAILPILOT <strong>AI</strong></span>
          </a>

          <nav className={menuOpen ? "nav-links nav-open" : "nav-links"} aria-label="Main navigation">
            <a href="#home" onClick={closeMenu}>Home</a>
            <a href="#features" onClick={closeMenu}>Features</a>
            <a href="#how-it-works" onClick={closeMenu}>How It Works</a>
            <a href="#about" onClick={closeMenu}>About</a>
            <a className="nav-login" href="#user-login" onClick={closeMenu}>Login</a>
            <a className="nav-admin" href="#admin-login" onClick={closeMenu}>Admin Login</a>
          </nav>

          <div className="nav-actions">
            <button
              className="icon-button"
              type="button"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            >
              {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <button
              className="icon-button menu-button"
              type="button"
              onClick={() => setMenuOpen(!menuOpen)}
              aria-label="Toggle navigation"
              aria-expanded={menuOpen}
            >
              {menuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>
      </header>

      <main>
        <section className="hero" id="home">
          <div className="hero-glow hero-glow-one" />
          <div className="hero-glow hero-glow-two" />
          <div className="hero-container">
            <div className="hero-copy">
              <div className="status-pill">
                <span><Zap size={13} fill="currentColor" /></span>
                Local AI. Complete human control.
              </div>
              <h1>Transform Your Inbox Into an <span>Intelligent Workspace.</span></h1>
              <p className="hero-lead">
                Let AI understand your emails, generate professional responses,
                and simplify your communication. You stay in control of every message.
              </p>
              <div className="hero-buttons">
                <a className="button button-primary" href="#login">
                  Get Started <ArrowRight size={17} />
                </a>
                <a className="button button-secondary" href="#features">
                  Explore Features
                </a>
              </div>
              <div className="trust-row">
                <span><CheckCircle2 size={16} /> Fully local processing</span>
                <span><ShieldCheck size={16} /> Approval required</span>
              </div>
            </div>

            <div className="hero-visual" aria-label="MailPilot email approval preview">
              <div className="visual-orbit orbit-one" />
              <div className="visual-orbit orbit-two" />
              <div className="email-window">
                <div className="window-bar">
                  <div className="window-dots"><i /><i /><i /></div>
                  <div className="window-account"><span /> support@company.com</div>
                </div>
                <div className="email-toolbar">
                  <span>Inbox</span>
                  <span className="live-status"><i /> Monitoring</span>
                </div>
                <div className="email-row">
                  <div className="sender-avatar">JS</div>
                  <div className="email-summary">
                    <div><strong>John Smith</strong><time>10:42 AM</time></div>
                    <b>Project timeline update</b>
                    <p>Could you share the updated delivery timeline and meeting availability?</p>
                  </div>
                  <span className="unread-dot" />
                </div>
                <div className="ai-card">
                  <div className="ai-card-heading">
                    <span className="ai-icon"><Sparkles size={16} /></span>
                    <div><strong>AI Generated Reply</strong><small>Professional tone</small></div>
                    <span className="ready-badge"><CheckCircle2 size={12} /> Ready</span>
                  </div>
                  <p>
                    Hi John, thank you for reaching out. I have reviewed your request
                    and will share the updated timeline shortly.
                  </p>
                  <div className="ai-actions">
                    <span className="reply-action">Edit reply</span>
                    <span className="reply-action approve-button">
                      <CheckCircle2 size={15} /> Approve Reply
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="features-section" id="features">
          <div className="section-heading">
            <span className="section-kicker">Built for controlled automation</span>
            <h2>One intelligent workspace.<br />Complete peace of mind.</h2>
            <p>Everything you need to understand, organize, and respond to email efficiently.</p>
          </div>
          <div className="feature-grid">
            {features.map(({ icon: Icon, title, text }) => (
              <article className="feature-card" key={title}>
                <div className="feature-icon"><Icon size={22} /></div>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="workflow-section" id="how-it-works">
          <div className="section-heading">
            <span className="section-kicker">How it works</span>
            <h2>From inbox to approved response.</h2>
            <p>A secure, visible workflow keeps every decision in your hands.</p>
          </div>
          <div className="workflow-grid">
            {workflow.map(({ icon: Icon, title, text }, index) => (
              <article className="workflow-step" key={title}>
                <div className="step-number">0{index + 1}</div>
                <div className="workflow-icon"><Icon size={23} /></div>
                <h3>{title}</h3>
                <p>{text}</p>
                {index < workflow.length - 1 && <ArrowRight className="step-arrow" size={18} />}
              </article>
            ))}
          </div>
        </section>

        <section className="login-section" id="login">
          <div className="login-card">
            <div>
              <span className="section-kicker">Choose your workspace</span>
              <h2>Ready to take control of your inbox?</h2>
              <p>User authentication and the administration console are prepared for the next development phase.</p>
            </div>
            <div className="login-actions">
              <a className="button button-primary" href="#user-login">
                <UserRound size={17} /> User Login
              </a>
              <a className="button button-secondary" href="#admin-login">
                <LockKeyhole size={17} /> Admin Login
              </a>
            </div>
          </div>
        </section>

        <section className="about-strip" id="about">
          <div><strong>100%</strong><span>Local AI processing</span></div>
          <div><strong>0</strong><span>Paid API requirements</span></div>
          <div><strong>1</strong><span>Human approval per send</span></div>
        </section>
      </main>

      <footer>
        <div className="footer-main">
          <div className="footer-brand">
            <a className="brand" href="#home">
              <span className="brand-mark"><Mail size={21} /></span>
              <span>MAILPILOT <strong>AI</strong></span>
            </a>
            <p>Your Inbox. Your AI. Your Approval.</p>
            <button type="button" className="footer-contact-button" onClick={() => setContactOpen(true)}>Contact Us</button>
          </div>
        </div>
        <div className="footer-bottom">
          <span>Copyright {new Date().getFullYear()} MailPilot AI.</span>
          <span><Clock3 size={14} /> Local-first email automation</span>
        </div>
      </footer>
      {contactOpen && <ContactModal onClose={() => setContactOpen(false)} />}
    </div>
  );
}
