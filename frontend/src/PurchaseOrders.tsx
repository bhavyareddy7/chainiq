import { useEffect, useState } from 'react'
import { Search, RefreshCw, ShoppingCart, Package } from 'lucide-react'

import { getOrders } from './api'
import type { PurchaseOrder } from './api'

function PurchaseOrders() {
  const [orders, setOrders] = useState<PurchaseOrder[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')

  async function loadOrders() {
    try {
      setLoading(true)
      setError('')

      const data = await getOrders(500)
      setOrders(data)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load orders'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadOrders()
  }, [])

  const filteredOrders = orders.filter((order) => {
    const query = search.toLowerCase()

    const matchesSearch =
      order.order_id.toString().includes(query) ||
      order.vendor_name.toLowerCase().includes(query)

    const matchesStatus =
      statusFilter === 'all' || order.status === statusFilter

    return matchesSearch && matchesStatus
  })

  const openOrders = orders.filter(
    (order) => order.status === 'open'
  ).length

  const deliveredOrders = orders.filter(
    (order) => order.status === 'delivered'
  ).length

  return (
    <div className="page-container">

      <section className="page-heading">
        <div>
          <div className="eyebrow">
            <span className="status-dot" />
            PROCUREMENT MANAGEMENT
          </div>

          <h1>Purchase Orders</h1>

          <p>
            Monitor, search and manage purchase order records.
          </p>
        </div>

        <button
          className="refresh-button"
          onClick={loadOrders}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Refresh Orders
        </button>
      </section>

      <section className="stats-grid">

        <div className="stat-card">
          <div className="stat-top">
            <span>Total Orders</span>
            <div className="stat-icon blue">
              <ShoppingCart size={20} />
            </div>
          </div>

          <div className="stat-value">
            {loading ? '...' : orders.length}
          </div>

          <div className="stat-footer">
            All database purchase orders
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Open Orders</span>
            <div className="stat-icon orange">
              <Package size={20} />
            </div>
          </div>

          <div className="stat-value">
            {loading ? '...' : openOrders}
          </div>

          <div className="stat-footer">
            Awaiting delivery
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Delivered Orders</span>
            <div className="stat-icon green">
              <ShoppingCart size={20} />
            </div>
          </div>

          <div className="stat-value">
            {loading ? '...' : deliveredOrders}
          </div>

          <div className="stat-footer">
            Delivery recorded
          </div>
        </div>

      </section>

      <section className="panel vendor-panel">

        <div className="panel-header">
          <div>
            <h3>Purchase Order Register</h3>
            <p>
              Search and filter purchase orders from your database.
            </p>
          </div>
        </div>

        <div className="order-toolbar">

          <div className="search-box order-search">
            <Search size={17} />

            <input
              type="text"
              placeholder="Search order ID or vendor..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <select
            className="order-filter"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="all">All Orders</option>
            <option value="open">Open Orders</option>
            <option value="delivered">Delivered Orders</option>
          </select>

        </div>

        {error && (
          <div className="error-banner">
            <span>{error}</span>

            <button onClick={loadOrders}>
              Retry
            </button>
          </div>
        )}

        <div className="table-wrapper">

          <table className="vendor-table">

            <thead>
              <tr>
                <th>ORDER ID</th>
                <th>VENDOR</th>
                <th>ORDER DATE</th>
                <th>QUANTITY</th>
                <th>PROMISED DATE</th>
                <th>LATEST ETA</th>
                <th>STATUS</th>
              </tr>
            </thead>

            <tbody>

              {loading ? (
                <tr>
                  <td colSpan={7}>Loading purchase orders...</td>
                </tr>
              ) : filteredOrders.length === 0 ? (
                <tr>
                  <td colSpan={7}>
                    No purchase orders match your search.
                  </td>
                </tr>
              ) : (
                filteredOrders.map((order) => (

                  <tr key={order.order_id}>

                    <td>
                      <strong>#{order.order_id}</strong>
                    </td>

                    <td>{order.vendor_name}</td>

                    <td>{order.order_date?.slice(0, 10) ?? '—'}</td>

                    <td>{order.quantity.toLocaleString()}</td>

                    <td>
                      {order.original_promised_date?.slice(0, 10) ?? '—'}
                    </td>

                    <td>
                      {order.latest_eta?.slice(0, 10) ?? '—'}
                    </td>

                    <td>
                      <span
                        className={`risk-badge ${
                          order.status === 'delivered'
                            ? 'low'
                            : 'high'
                        }`}
                      >
                        {order.status}
                      </span>
                    </td>

                  </tr>

                ))
              )}

            </tbody>

          </table>

        </div>

        <div className="order-footer">
          Showing {filteredOrders.length} of {orders.length} orders
        </div>

      </section>

    </div>
  )
}

export default PurchaseOrders