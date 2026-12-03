"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Activity, BarChart3, LogOut, Mail, Settings, ShoppingBag, Users, Store } from "lucide-react";
import { request } from "@/services/api";

const links = [
  { href: "/", label: "Dashboard", icon: BarChart3 },
  { href: "/customers", label: "Customers", icon: Users },
  { href: "/orders", label: "Orders", icon: ShoppingBag },
  { href: "/insights", label: "AI Insights", icon: Activity },
  { href: "/emails", label: "Email Management", icon: Mail },
  { href: "/settings", label: "Settings", icon: Settings },
];

export default function AppShell({ children }) {
  const pathname = usePathname();
  const [email, setEmail] = useState("");
  const [authenticated, setAuthenticated] = useState(false);
  const [checking, setChecking] = useState(true);
  const [loginError, setLoginError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!window.localStorage.getItem("crm-token")) {
      setChecking(false);
      return;
    }
    // Validate the saved token before showing protected CRM pages.
    request("/auth/me")
      .then((user) => { setEmail(user.email); setAuthenticated(true); })
      .catch(() => window.localStorage.removeItem("crm-token"))
      .finally(() => setChecking(false));
  }, []);

  async function signIn(event) {
    event.preventDefault();
    setBusy(true);
    setLoginError("");
    const form = new FormData(event.currentTarget);
    try {
      // Exchange the login form for a bearer token used by later API requests.
      const token = await request("/auth/login", {
        method: "POST",
        data: { email: form.get("email"), password: form.get("password") },
      });
      window.localStorage.setItem("crm-token", token.access_token);
      window.location.reload();
    } catch (error) {
      setLoginError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    setBusy(true);
    setLoginError("");
    try {
      // Revoke the active JWT before removing it from this browser.
      await request("/auth/logout", { method: "POST" });
    } catch (error) {
      setLoginError(`Server logout failed: ${error.message}`);
    } finally {
      window.localStorage.removeItem("crm-token");
      setEmail("");
      setAuthenticated(false);
      setBusy(false);
    }
  }

  if (checking) return <div className="login-screen"><div className="card panel">Loading CRM…</div></div>;
  if (!authenticated) {
    return (
      <main className="login-screen">
        <form className="login-card" onSubmit={signIn}>
          <div className="brand" style={{ margin: "0 0 25px" }}><span className="brand-mark"><Store size={19} /></span> Commerce CRM</div>
          <h1>Welcome back</h1>
          <p>Sign in with the admin credentials configured in your backend environment.</p>
          {loginError && <div className="notice error">{loginError}</div>}
          <div className="field"><label htmlFor="email">Email</label><input id="email" name="email" className="input" type="email" required autoComplete="username" /></div>
          <div className="field"><label htmlFor="password">Password</label><input id="password" name="password" className="input" type="password" required autoComplete="current-password" /></div>
          <button className="button" disabled={busy} style={{ width: "100%", marginTop: 6 }}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>
      </main>
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark"><Store size={19} /></span> Commerce CRM</div>
        <div className="nav-label">Workspace</div>
        <nav className="nav-list" aria-label="Main navigation">
          {links.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href} className={`nav-link ${pathname === href ? "active" : ""}`}>
              <Icon size={17} strokeWidth={1.8} />{label}
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">Connected workspace<br /><strong style={{ color: "#59665e", fontWeight: 600 }}>WooCommerce CRM</strong></div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <span className="topbar-title">Customer relationship workspace</span>
          <div className="topbar-actions">
            <span className="topbar-user">{email}</span>
            <button className="button secondary" type="button" onClick={signOut} disabled={busy}>
              <LogOut size={15} />
              {busy ? "Signing out…" : "Log out"}
            </button>
          </div>
        </header>
        <div className="content">{children}</div>
      </main>
    </div>
  );
}

