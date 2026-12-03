"use client";

import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import AppShell from "@/components/AppShell";
import { request } from "@/services/api";

export default function InsightsPage() {
  const [customers, setCustomers] = useState([]);
  const [customerId, setCustomerId] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // Load customer choices used to scope AI questions and summaries.
  useEffect(() => {
    request("/customers")
      .then(setCustomers)
      .catch((err) => setError(err.message));
  }, []);

  async function run(path, payload) {
    setError("");
    setAnswer(null);
    setBusy(true);
    try {
      // Submit either the user's question or a request for structured insights.
      const result = await request(path, { method: "POST", data: payload });
      setAnswer(result.answer || result.insights);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <AppShell>
      <div className="page-heading">
        <div>
          <h1>AI Insights</h1>
          <p>
            Ask questions about customer behavior and get grounded suggestions.
          </p>
        </div>
      </div>
      {error && <div className="notice error">{error}</div>}
      <div className="two-column">
        <section className="card panel">
          <h2>
            <Sparkles
              size={16}
              color="#237b58"
              style={{ verticalAlign: "middle", marginRight: 7 }}
            />
            Ask your CRM
          </h2>
          <div className="field">
            <label htmlFor="insight-customer">Customer scope</label>
            <select
              id="insight-customer"
              className="select"
              value={customerId}
              onChange={(event) => setCustomerId(event.target.value)}
            >
              <option value="">All customers</option>
              {customers.map((customer) => (
                <option key={customer.id} value={customer.id}>
                  {customer.first_name} {customer.last_name} · {customer.email}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="question">Your question</label>
            <textarea
              id="question"
              className="textarea"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Which customers have not ordered recently? What patterns do you see?"
            />
          </div>
          <button
            className="button"
            disabled={busy || question.trim().length < 3}
            onClick={() =>
              run("/ai/ask", {
                question,
                customer_id: customerId ? Number(customerId) : null,
              })
            }
          >
            {busy ? "Thinking…" : "Ask question"}
          </button>
        </section>
        <section className="card panel">
          <h2>Customer summary</h2>
          <p style={{ color: "#78827d", fontSize: 12, lineHeight: 1.6 }}>
            Generate a concise view of recent buying activity and practical
            follow-up opportunities from your CRM records.
          </p>
          <div className="field">
            <label htmlFor="summary-customer">Customer scope</label>
            <select
              id="summary-customer"
              className="select"
              value={customerId}
              onChange={(event) => setCustomerId(event.target.value)}
            >
              <option value="">All customers</option>
              {customers.map((customer) => (
                <option key={customer.id} value={customer.id}>
                  {customer.first_name} {customer.last_name} · {customer.email}
                </option>
              ))}
            </select>
          </div>
          <button
            className="button secondary"
            disabled={busy}
            onClick={() =>
              run(
                `/ai/insights${customerId ? `?customer_id=${customerId}` : ""}`,
                {},
              )
            }
          >
            {busy ? "Generating…" : "Generate insights"}
          </button>
        </section>
      </div>
      {answer && (
        <section className="card panel" style={{ marginTop: 18 }}>
          <h2>AI response</h2>
          <div className="answer">
            {typeof answer === "string" ? (
              answer
            ) : (
              <>
                <p>{answer.summary}</p>
                <ul>
                  {answer.recommendations.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </>
            )}
          </div>
        </section>
      )}
    </AppShell>
  );
}
