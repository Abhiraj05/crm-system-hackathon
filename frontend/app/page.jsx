"use client";

import Link from "next/link";
import { useState } from "react";
import {
  ArrowUpRight,
  CircleDollarSign,
  ShoppingBag,
  Users,
  RefreshCw,
  Mail,
  Activity,
} from "lucide-react";
import AppShell from "@/components/AppShell";
import { useApi } from "@/hooks/useApi";
import { request } from "@/services/api";

const money = (value) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value || 0);

export default function DashboardPage() {
  // Load summary totals and recent activity when the dashboard mounts.
  const { data, loading, error, refresh } = useApi(
    () => request("/dashboard"),
    [],
  );
  const [syncError, setSyncError] = useState("");
  async function sync() {
    setSyncError("");
    try {
      // Import store orders and customers, then refresh the dashboard summary.
      await request("/sync/orders", { method: "POST" });
      await request("/sync/customers", { method: "POST" });
      refresh();
    } catch (err) {
      setSyncError(err.message);
    }
  }
  const stats = [
    {
      label: "Total customers",
      value: data?.customers?.toLocaleString() ?? "—",
      icon: Users,
      caption: "In your CRM",
    },
    {
      label: "Total orders",
      value: data?.orders?.toLocaleString() ?? "—",
      icon: ShoppingBag,
      caption: "Synced and manual",
    },
    {
      label: "Revenue tracked",
      value: data ? money(data.revenue) : "—",
      icon: CircleDollarSign,
      caption: "Across all orders",
    },
    {
      label: "Store connection",
      value: "WooCommerce",
      icon: RefreshCw,
      caption: "Sync on demand",
    },
  ];
  return (
    <AppShell>
      <div className="page-heading">
        <div>
          <h1>Dashboard</h1>
          <p>Here’s what’s happening with your store today.</p>
        </div>
        <button className="button" onClick={sync}>
          <RefreshCw size={14} /> Sync store
        </button>
      </div>
      {error && <div className="notice error">{error}</div>}
      {syncError && <div className="notice error">{syncError}</div>}
      <div className="stats-grid">
        {stats.map(({ label, value, icon: Icon, caption }) => (
          <div className="card stat-card" key={label}>
            <div className="stat-top">
              <span>{label}</span>
              <span className="stat-icon">
                <Icon size={16} />
              </span>
            </div>
            <div className="stat-value">{loading ? "…" : value}</div>
            <div className="stat-caption">{caption}</div>
          </div>
        ))}
      </div>
      <section className="card section-card">
        <div className="section-header">
          <h2>Recent orders</h2>
          <Link href="/orders">
            View all{" "}
            <ArrowUpRight size={13} style={{ verticalAlign: "middle" }} />
          </Link>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Order</th>
                <th>Customer</th>
                <th>Date</th>
                <th>Status</th>
                <th>Amount</th>
              </tr>
            </thead>
            <tbody>
              {data?.recent_orders?.map((order) => (
                <tr key={order.id}>
                  <td>#{order.number || order.id}</td>
                  <td>{order.customer_email || "Guest customer"}</td>
                  <td>{new Date(order.ordered_at).toLocaleDateString()}</td>
                  <td>
                    <span className={`status ${order.status}`}>
                      {order.status}
                    </span>
                  </td>
                  <td>{money(order.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!loading && !data?.recent_orders?.length && (
            <div className="empty-state">
              No orders yet. Connect and sync your WooCommerce store to get
              started.
            </div>
          )}
        </div>
      </section>
      <section className="card section-card" style={{ marginTop: 18 }}>
        <div className="section-header">
          <h2>Recent activity</h2>
        </div>
        <div style={{ padding: "4px 20px" }}>
          {data?.recent_activity?.map((item) => (
            <div
              key={item.id}
              style={{
                alignItems: "center",
                borderBottom: "1px solid #eef0ef",
                display: "flex",
                gap: 12,
                padding: "14px 0",
              }}
            >
              <span className="stat-icon" style={{ flexShrink: 0 }}>
                {item.kind === "email" ? (
                  <Mail size={15} />
                ) : (
                  <Activity size={15} />
                )}
              </span>
              <div style={{ flex: 1 }}>
                <div style={{ color: "#56625b", fontSize: 12 }}>
                  {item.description}
                </div>
                <div style={{ color: "#9aa39e", fontSize: 10, marginTop: 5 }}>
                  {new Date(item.created_at).toLocaleString()}
                </div>
              </div>
            </div>
          ))}
          {!loading && !data?.recent_activity?.length && (
            <div className="empty-state">
              Customer and order activity will appear here.
            </div>
          )}
        </div>
      </section>
    </AppShell>
  );
}
