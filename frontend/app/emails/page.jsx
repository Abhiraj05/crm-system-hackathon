"use client";

import { useEffect, useState } from "react";
import { Check, Mail, Plus, Send, Sparkles } from "lucide-react";
import AppShell from "@/components/AppShell";
import { request } from "@/services/api";

export default function EmailsPage() {
  const [templates, setTemplates] = useState([]);
  const [communications, setCommunications] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [templateForm, setTemplateForm] = useState({
    name: "",
    subject: "",
    body: "",
  });
  const [draft, setDraft] = useState({
    customer_id: "",
    recipient: "",
    subject: "",
    body: "",
  });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      // Fetch templates, communication history, and customers for this workspace.
      const [t, c, u] = await Promise.all([
        request("/email-templates"),
        request("/communications"),
        request("/customers"),
      ]);
      setTemplates(t);
      setCommunications(c);
      setCustomers(u);
    } catch (err) {
      setError(err.message);
    }
  }
  useEffect(() => {
    load();
  }, []);
  function chooseCustomer(id) {
    const customer = customers.find((item) => String(item.id) === id);
    setDraft({ ...draft, customer_id: id, recipient: customer?.email || "" });
  }
  async function saveTemplate(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    try {
      // Persist the template for later use when composing customer emails.
      await request("/email-templates", { method: "POST", data: templateForm });
      setTemplateForm({ name: "", subject: "", body: "" });
      setMessage("Template saved.");
      load();
    } catch (err) {
      setError(err.message);
    }
  }
  async function saveDraft(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      // Save the composed message as a draft for review before approval or delivery.
      const result = await request("/communications", {
        method: "POST",
        data: {
          ...draft,
          customer_id: draft.customer_id ? Number(draft.customer_id) : null,
        },
      });
      setMessage(`Draft #${result.id} saved for review.`);
      setDraft({ customer_id: "", recipient: "", subject: "", body: "" });
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  async function generateDraft() {
    setBusy(true);
    setError("");
    try {
      // Ask the backend AI service for a structured subject and email body.
      const result = await request("/ai/email-draft", {
        method: "POST",
        data: {
          ...draft,
          customer_id: draft.customer_id ? Number(draft.customer_id) : null,
        },
      });
      setDraft({ ...draft, subject: result.subject, body: result.body });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  async function action(id, verb) {
    setError("");
    setMessage("");
    try {
      // Approve or send the communication, then reload its current delivery status.
      await request(`/communications/${id}/${verb}`, { method: "POST" });
      setMessage(`Email ${verb === "send" ? "sent" : "approved"}.`);
      load();
    } catch (err) {
      setError(err.message);
    }
  }
  return (
    <AppShell>
      <div className="page-heading">
        <div>
          <h1>Email Management</h1>
          <p>Create reusable templates, review drafts, and track delivery.</p>
        </div>
      </div>
      {error && <div className="notice error">{error}</div>}
      {message && <div className="notice success">{message}</div>}
      <div className="two-column">
        <form className="card panel" onSubmit={saveTemplate}>
          <h2>
            <Mail
              size={16}
              color="#237b58"
              style={{ verticalAlign: "middle", marginRight: 7 }}
            />
            New template
          </h2>
          <div className="field">
            <label htmlFor="template-name">Template name</label>
            <input
              id="template-name"
              className="input"
              required
              value={templateForm.name}
              onChange={(event) =>
                setTemplateForm({ ...templateForm, name: event.target.value })
              }
            />
          </div>
          <div className="field">
            <label htmlFor="template-subject">Subject</label>
            <input
              id="template-subject"
              className="input"
              required
              value={templateForm.subject}
              onChange={(event) =>
                setTemplateForm({
                  ...templateForm,
                  subject: event.target.value,
                })
              }
            />
          </div>
          <div className="field">
            <label htmlFor="template-body">Body</label>
            <textarea
              id="template-body"
              className="textarea"
              required
              value={templateForm.body}
              onChange={(event) =>
                setTemplateForm({ ...templateForm, body: event.target.value })
              }
            />
          </div>
          <button className="button">
            <Plus size={14} /> Save template
          </button>
          {templates.length > 0 && (
            <div style={{ color: "#77827b", fontSize: 11, marginTop: 14 }}>
              Saved templates: {templates.map((item) => item.name).join(", ")}
            </div>
          )}
        </form>
        <form className="card panel" onSubmit={saveDraft}>
          <h2>Compose email</h2>
          {templates.length > 0 && (
            <div className="field">
              <label htmlFor="email-template">Start from template</label>
              <select
                id="email-template"
                className="select"
                defaultValue=""
                onChange={(event) => {
                  const template = templates.find(
                    (item) => String(item.id) === event.target.value,
                  );
                  if (template)
                    setDraft({
                      ...draft,
                      subject: template.subject,
                      body: template.body,
                    });
                }}
              >
                <option value="">Choose a saved template</option>
                {templates.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div className="field">
            <label htmlFor="email-customer">Customer</label>
            <select
              id="email-customer"
              className="select"
              value={draft.customer_id}
              onChange={(event) => chooseCustomer(event.target.value)}
            >
              <option value="">Choose customer (optional)</option>
              {customers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.first_name} {item.last_name} · {item.email}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="email-recipient">Recipient</label>
            <input
              id="email-recipient"
              type="email"
              required
              className="input"
              value={draft.recipient}
              onChange={(event) =>
                setDraft({ ...draft, recipient: event.target.value })
              }
            />
          </div>
          <div className="field">
            <label htmlFor="email-subject">Subject</label>
            <input
              id="email-subject"
              required
              className="input"
              value={draft.subject}
              onChange={(event) =>
                setDraft({ ...draft, subject: event.target.value })
              }
            />
          </div>
          <div className="field">
            <label htmlFor="email-body">Message</label>
            <textarea
              id="email-body"
              required
              className="textarea"
              value={draft.body}
              onChange={(event) =>
                setDraft({ ...draft, body: event.target.value })
              }
              placeholder="Write the email draft to be reviewed…"
            />
          </div>
          <div className="toolbar">
            <button
              type="button"
              className="button secondary"
              disabled={busy || !draft.recipient || !draft.subject}
              onClick={generateDraft}
            >
              <Sparkles size={14} /> {busy ? "Working…" : "Draft with AI"}
            </button>
            <button className="button" disabled={busy}>
              <Plus size={14} /> Save for review
            </button>
          </div>
        </form>
      </div>
      <section className="card section-card" style={{ marginTop: 20 }}>
        <div className="section-header">
          <h2>Communication history</h2>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Recipient</th>
                <th>Subject</th>
                <th>Created</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {communications.map((item) => (
                <tr key={item.id}>
                  <td>{item.recipient}</td>
                  <td>{item.subject}</td>
                  <td>{new Date(item.created_at).toLocaleDateString()}</td>
                  <td>
                    <span className={`status ${item.status}`}>
                      {item.status}
                    </span>
                  </td>
                  <td>
                    {item.status === "draft" && (
                      <button
                        className="button secondary"
                        onClick={() => action(item.id, "approve")}
                      >
                        <Check size={13} /> Approve
                      </button>
                    )}
                    {item.status === "approved" && (
                      <button
                        className="button"
                        onClick={() => action(item.id, "send")}
                      >
                        <Send size={13} /> Send
                      </button>
                    )}
                    {item.status === "sent" && item.sent_at && (
                      <span style={{ color: "#78827d", fontSize: 11 }}>
                        {new Date(item.sent_at).toLocaleString()}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!communications.length && (
            <div className="empty-state">
              No emails yet. Create a draft to start your communication history.
            </div>
          )}
        </div>
      </section>
    </AppShell>
  );
}
