"use client";

import { useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import AppShell from "@/components/AppShell";
import { useApi } from "@/hooks/useApi";
import { request } from "@/services/api";

const money = (value, currency) => new Intl.NumberFormat("en-US", { style: "currency", currency: currency || "USD" }).format(value || 0);

export default function OrdersPage() {
  const [status, setStatus] = useState("");
  const [filters, setFilters] = useState({ status: "", start: "", end: "" });
  const [error, setError] = useState("");
  const query = new URLSearchParams();
  if (filters.status) query.set("status", filters.status);
  if (filters.start) query.set("start_date", new Date(`${filters.start}T00:00:00`).toISOString());
  if (filters.end) query.set("end_date", new Date(`${filters.end}T23:59:59`).toISOString());
  // Reload orders when the selected status or date range changes.
  const { data: orders, loading, refresh } = useApi(() => request(`/orders${query.size ? `?${query}` : ""}`), [filters]);

  async function sync() {
    try {
      // Import store orders and refresh the list after synchronization.
      await request("/sync/orders", { method: "POST" });
      setError("");
      refresh();
    }
    catch (err) { setError(err.message); }
  }
  return <AppShell>
    <div className="page-heading"><div><h1>Orders</h1><p>Track order status, dates, and sales from your store.</p></div><button className="button" onClick={sync}><RefreshCw size={14} /> Sync orders</button></div>
    {error && <div className="notice error">{error}</div>}
    <form className="toolbar" onSubmit={(event) => { event.preventDefault(); const values = new FormData(event.currentTarget); setFilters({ status, start: values.get("start"), end: values.get("end") }); }}>
      <select aria-label="Order status" className="select" value={status} onChange={(event) => setStatus(event.target.value)}>
        <option value="">All statuses</option><option value="processing">Processing</option><option value="completed">Completed</option><option value="on-hold">On hold</option><option value="pending">Pending</option><option value="cancelled">Cancelled</option><option value="refunded">Refunded</option>
      </select>
      <input className="input" aria-label="Start date" name="start" type="date" />
      <input className="input" aria-label="End date" name="end" type="date" />
      <button className="button secondary"><Search size={14} /> Filter</button>
    </form>
    <section className="card section-card"><div className="table-wrap"><table>
      <thead><tr><th>Order</th><th>Customer email</th><th>Order date</th><th>Status</th><th>Total</th></tr></thead>
      <tbody>{orders?.map((order) => <tr key={order.id}><td><strong style={{ color: "#344139" }}>#{order.number || order.id}</strong></td><td>{order.customer_email || "Guest customer"}</td><td>{new Date(order.ordered_at).toLocaleString()}</td><td><span className={`status ${order.status}`}>{order.status}</span></td><td>{money(order.total, order.currency)}</td></tr>)}</tbody>
    </table>{loading && <div className="empty-state">Loading orders…</div>}{!loading && !orders?.length && <div className="empty-state">No orders match these filters. Sync WooCommerce to import your orders.</div>}</div></section>
  </AppShell>;
}

