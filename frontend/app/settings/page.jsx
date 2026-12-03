"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, CircleHelp } from "lucide-react";
import AppShell from "@/components/AppShell";
import { request } from "@/services/api";

export default function SettingsPage() {
  const [settings, setSettings] = useState(null);
  const [error, setError] = useState("");
  // Fetch integration readiness without exposing backend secret values.
  useEffect(() => {
    request("/settings")
      .then(setSettings)
      .catch((err) => setError(err.message));
  }, []);
  return (
    <AppShell>
      <div className="page-heading">
        <div>
          <h1>Settings</h1>
          <p>Manage integrations and configuration status.</p>
        </div>
      </div>
      {error && <div className="notice error">{error}</div>}
      <section className="card panel" style={{ maxWidth: 760 }}>
        <h2>Integrations</h2>
        <div style={{ borderTop: "1px solid #eef0ef" }}>
          {[
            [
              "WooCommerce",
              settings?.woocommerce_configured,
              "Sync customers and orders from your store.",
            ],
            [
              "Groq AI",
              settings?.ai_configured,
              "Power customer insights and personalized email drafts.",
            ],
            [
              "Email delivery (SMTP)",
              settings?.smtp_configured,
              "Send approved customer communications.",
            ],
          ].map(([name, ready, description]) => (
            <div
              key={name}
              style={{
                alignItems: "center",
                borderBottom: "1px solid #eef0ef",
                display: "flex",
                justifyContent: "space-between",
                padding: "17px 0",
              }}
            >
              <div>
                <div style={{ fontSize: 13, fontWeight: 650, marginBottom: 5 }}>
                  {name}
                </div>
                <div style={{ color: "#88938c", fontSize: 11 }}>
                  {description}
                </div>
              </div>
              {settings ? (
                <span
                  className="status"
                  style={
                    ready ? {} : { background: "#fff5e6", color: "#a86e17" }
                  }
                >
                  {ready ? (
                    <>
                      <CheckCircle2 size={12} style={{ marginRight: 4 }} />
                      Configured
                    </>
                  ) : (
                    "Not configured"
                  )}
                </span>
              ) : (
                <span style={{ color: "#9aa39e", fontSize: 12 }}>
                  Checking…
                </span>
              )}
            </div>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
