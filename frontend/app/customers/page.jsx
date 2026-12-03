"use client";

import { useState } from "react";
import { Plus, Search, RefreshCw, Pencil, Trash2, History } from "lucide-react";
import AppShell from "@/components/AppShell";
import { useApi } from "@/hooks/useApi";
import { request } from "@/services/api";

const blank = {
  first_name: "",
  last_name: "",
  email: "",
  phone: "",
  company: "",
};

export default function CustomersPage() {
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState(false);
  const [history, setHistory] = useState(null);
  const [form, setForm] = useState(blank);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  // Reload the customer list whenever the submitted search term changes.
  const {
    data: customers,
    loading,
    refresh,
  } = useApi(
    () => request(`/customers?q=${encodeURIComponent(query)}`),
    [query],
  );

  function openForm(customer = null) {
    setEditing(customer || false);
    setForm(customer ? { ...blank, ...customer } : blank);
    setMessage("");
    setError("");
  }
  async function save(event) {
    event.preventDefault();
    setError("");
    try {
      // Use POST for new records and PUT when editing an existing customer.
      await request(editing ? `/customers/${editing.id}` : "/customers", {
        method: editing ? "PUT" : "POST",
        data: form,
      });
      setEditing(false);
      setMessage(editing ? "Customer updated." : "Customer added.");
      refresh();
    } catch (err) {
      setError(err.message);
    }
  }
  async function remove(customer) {
    if (!window.confirm(`Delete ${customer.email}?`)) return;
    try {
      // Delete the selected customer, then reload the current search results.
      await request(`/customers/${customer.id}`, { method: "DELETE" });
      refresh();
    } catch (err) {
      setError(err.message);
    }
  }
  async function sync() {
    try {
      // Import WooCommerce customers and refresh the list with the sync result.
      const result = await request("/sync/customers", { method: "POST" });
      setMessage(`Synced ${result.synced} customer records from WooCommerce.`);
      refresh();
    } catch (err) {
      setError(err.message);
    }
  }
  async function viewHistory(customer) {
    setError("");
    try {
      // Load this customer's linked orders for the history dialog.
      const orders = await request(`/customers/${customer.id}/orders`);
      setHistory({ customer, orders });
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <AppShell>
      <div className="page-heading">
        <div>
          <h1>Customers</h1>
          <p>Manage your customer relationships in one place.</p>
        </div>
        <div className="toolbar" style={{ margin: 0 }}>
          <button className="button secondary" onClick={sync}>
            <RefreshCw size={14} /> Sync customers
          </button>
          <button className="button" onClick={() => openForm()}>
            <Plus size={15} /> Add customer
          </button>
        </div>
      </div>
      {message && <div className="notice success">{message}</div>}
      {error && <div className="notice error">{error}</div>}
      <form
        className="toolbar"
        onSubmit={(event) => {
          event.preventDefault();
          setQuery(search);
        }}
      >
        <Search size={16} color="#7c8980" />
        <input
          className="input search-input"
          aria-label="Search customers"
          placeholder="Search name, email or company"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <button className="button secondary">Search</button>
      </form>
      <section className="card section-card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Customer</th>
                <th>Email</th>
                <th>Company</th>
                <th>Phone</th>
                <th>Source</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {customers?.map((customer) => (
                <tr key={customer.id}>
                  <td>
                    <strong style={{ color: "#344139" }}>
                      {`${customer.first_name} ${customer.last_name}`.trim() ||
                        "New customer"}
                    </strong>
                  </td>
                  <td>{customer.email}</td>
                  <td>{customer.company || "—"}</td>
                  <td>{customer.phone || "—"}</td>
                  <td>
                    <span className="status">{customer.source}</span>
                  </td>
                  <td>
                    <button
                      className="button secondary"
                      style={{ padding: 7, marginRight: 6 }}
                      aria-label={`View order history for ${customer.email}`}
                      onClick={() => viewHistory(customer)}
                    >
                      <History size={14} />
                    </button>
                    <button
                      className="button secondary"
                      style={{ padding: 7, marginRight: 6 }}
                      aria-label={`Edit ${customer.email}`}
                      onClick={() => openForm(customer)}
                    >
                      <Pencil size={14} />
                    </button>
                    <button
                      className="button secondary"
                      style={{ padding: 7, color: "#a43e32" }}
                      aria-label={`Delete ${customer.email}`}
                      onClick={() => remove(customer)}
                    >
                      <Trash2 size={14} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!loading && !customers?.length && (
            <div className="empty-state">
              No customers found. Add one or sync from WooCommerce.
            </div>
          )}
          {loading && <div className="empty-state">Loading customers…</div>}
        </div>
      </section>
      {editing !== false && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setEditing(false);
          }}
        >
          <form className="modal" onSubmit={save}>
            <h2>{editing ? "Edit customer" : "Add customer"}</h2>
            {error && <div className="notice error">{error}</div>}
            {[
              ["first_name", "First name"],
              ["last_name", "Last name"],
              ["email", "Email"],
              ["phone", "Phone"],
              ["company", "Company"],
            ].map(([key, label]) => (
              <div className="field" key={key}>
                <label htmlFor={`customer-${key}`}>{label}</label>
                <input
                  id={`customer-${key}`}
                  className="input"
                  type={key === "email" ? "email" : "text"}
                  required={key === "email"}
                  value={form[key]}
                  onChange={(event) =>
                    setForm({ ...form, [key]: event.target.value })
                  }
                />
              </div>
            ))}
            <div className="modal-actions">
              <button
                type="button"
                className="button secondary"
                onClick={() => setEditing(false)}
              >
                Cancel
              </button>
              <button className="button">Save customer</button>
            </div>
          </form>
        </div>
      )}
      {history && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setHistory(null);
          }}
        >
          <section className="modal" style={{ maxWidth: 680 }}>
            <h2>
              Order history · {history.customer.first_name}{" "}
              {history.customer.last_name}
            </h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Order</th>
                    <th>Date</th>
                    <th>Status</th>
                    <th>Total</th>
                  </tr>
                </thead>
                <tbody>
                  {history.orders.map((order) => (
                    <tr key={order.id}>
                      <td>#{order.number || order.id}</td>
                      <td>{new Date(order.ordered_at).toLocaleDateString()}</td>
                      <td>
                        <span className={`status ${order.status}`}>
                          {order.status}
                        </span>
                      </td>
                      <td>
                        {new Intl.NumberFormat("en-US", {
                          style: "currency",
                          currency: order.currency || "USD",
                        }).format(order.total || 0)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!history.orders.length && (
                <div className="empty-state">
                  No orders are linked to this customer yet.
                </div>
              )}
            </div>
            <div className="modal-actions">
              <button
                className="button secondary"
                onClick={() => setHistory(null)}
              >
                Close
              </button>
            </div>
          </section>
        </div>
      )}
    </AppShell>
  );
}
