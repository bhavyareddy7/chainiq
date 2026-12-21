import { useEffect, useMemo, useState } from 'react'
import {
  RefreshCw,
  Search,
  Package,
  CheckCircle2,
  Clock,
  AlertTriangle,
} from 'lucide-react'

import { getOrders } from './api'
import type { PurchaseOrder } from './api'

function Production() {
  const [orders, setOrders] = useState<PurchaseOrder[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')

  async function loadProduction() {
    try {
      setLoading(true)
      setError('')

      const data = await getOrders(500)
      setOrders(data)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load production records',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadProduction()
  }, [])

  const openOrders = orders.filter(
    (order) => order.status === 'open',
  )

  const deliveredOrders = orders.filter(
    (order) => order.status === 'delivered',
  )

  const overdueOrders = openOrders.filter((order) => {
    const eta = order.latest_eta || order.original_promised_date

    return eta && new Date(eta).getTime() < Date.now()
  })

  const filteredOrders = useMemo(() => {
    const query = search.toLowerCase()

    return orders.filter((order) => {
      const matchesSearch =
        order.order_id.toString().includes(query) ||
        order.vendor_name.toLowerCase().includes(query)

      const matchesFilter =
        filter === 'all' || order.status === filter

      return matchesSearch && matchesFilter
    })
  }, [orders, search, filter])

  return (
    <div className="page-container">

      <section className="page-heading">
        <div>
          <div className="eyebrow">
            <span className="status-dot" />
            OPERATIONS & PRODUCTION CONTROL
          </div>

          <h1>Production Monitoring</h1>

          <p>
            Monitor purchase order progress, pending operations
            and delivery commitments.
          </p>
        </div>

        <button
          className="refresh-button"
          onClick={loadProduction}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Refresh Data
        </button>
      </section>

      {error && (
        <div className="error-banner">
          <AlertTriangle size={19} />
          <div>
            <strong>Unable to load production records</strong>
            <p>{error}</p>
          </div>
        </div>
      )}

      <section className="stats-grid">

        <div className="stat-card">
          <div className="stat-top">
            <span>Total Orders</span>
            <div className="stat-icon blue">
              <Package size={20} />
            </div>
          </div>

          <div className="stat-value">
            {loading ? '...' : orders.length}
          </div>

          <div className="stat-footer">
            <span>Orders in database</span>
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Open Orders</span>
            <div className="stat-icon orange">
              <Clock size={20} />
            </div>
          </div>

          <div className="stat-value">
            {loading ? '...' : openOrders.length}
          </div>

          <div className="stat-footer">
            <span>Awaiting completion</span>
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Delivered Orders</span>
            <div className="stat-icon green">
              <CheckCircle2 size={20} />
            </div>
          </div>

          <div className="stat-value">
            {loading ? '...' : deliveredOrders.length}
          </div>

          <div className="stat-footer">
            <span>Delivery recorded</span>
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Past ETA</span>
            <div className="stat-icon orange">
              <AlertTriangle size={20} />
            </div>
          </div>

          <div className="stat-value">
            {loading ? '...' : overdueOrders.length}
          </div>

          <div className="stat-footer">
            <span>Open orders past estimated date</span>
          </div>
        </div>

      </section>

      <section className="charts-grid">

        <div className="panel">
          <div className="panel-header">
            <div>
              <h3>Production Order Status</h3>
              <p>Current order status distribution</p>
            </div>
          </div>

          <div className="summary-metric">
            <span>Open orders</span>
            <strong>{loading ? '—' : openOrders.length}</strong>
          </div>

          <div className="summary-metric">
            <span>Delivered orders</span>
            <strong>{loading ? '—' : deliveredOrders.length}</strong>
          </div>

          <div className="summary-metric">
            <span>Total orders</span>
            <strong>{loading ? '—' : orders.length}</strong>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <h3>Operational Attention</h3>
              <p>Orders requiring further review</p>
            </div>
          </div>

          <div className="alert-list">
            <div className="alert-item">
              <div className="alert-icon orange">
                <Clock size={18} />
              </div>

              <div>
                <strong>Open orders</strong>
                <p>
                  {loading ? 'Loading...' : `${openOrders.length} orders remain open.`}
                </p>
              </div>
            </div>

            <div className="alert-item">
              <div className="alert-icon red">
                <AlertTriangle size={18} />
              </div>

              <div>
                <strong>Past estimated date</strong>
                <p>
                  {loading ? 'Loading...' : `${overdueOrders.length} open orders have passed their estimated date.`}
                </p>
              </div>
            </div>

            <div className="alert-item">
              <div className="alert-icon green">
                <CheckCircle2 size={18} />
              </div>

              <div>
                <strong>Delivery records</strong>
                <p>
                  {loading ? 'Loading...' : `${deliveredOrders.length} orders have recorded deliveries.`}
                </p>
              </div>
            </div>
          </div>
        </div>

      </section>

      <section className="panel vendor-panel">

        <div className="panel-header">
          <div>
            <h3>Production Order Register</h3>
            <p>
              Track order commitments and estimated delivery dates.
            </p>
          </div>

          <span className="record-count">
            {filteredOrders.length} orders
          </span>
        </div>

        <div className="order-toolbar">

          <div className="order-search">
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
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
          >
            <option value="all">All orders</option>
            <option value="open">Open orders</option>
            <option value="delivered">Delivered orders</option>
          </select>

        </div>

        {loading ? (
          <div className="chart-placeholder">
            Loading production records...
          </div>
        ) : (
          <div className="table-container">

            <table className="vendor-table">
              <thead>
                <tr>
                  <th>ORDER ID</th>
                  <th>VENDOR</th>
                  <th>QUANTITY</th>
                  <th>ORDER DATE</th>
                  <th>PROMISED DATE</th>
                  <th>LATEST ETA</th>
                  <th>STATUS</th>
                </tr>
              </thead>

              <tbody>
                {filteredOrders.map((order) => {
                  const eta =
                    order.latest_eta ||
                    order.original_promised_date

                  const isPastEta =
                    order.status === 'open' &&
                    Boolean(eta) &&
                    new Date(eta).getTime() < Date.now()

                  return (
                    <tr key={order.order_id}>
                      <td>
                        <strong>#{order.order_id}</strong>
                      </td>

                      <td>
                        <div className="vendor-name">
                          {order.vendor_name}
                        </div>
                      </td>

                      <td>
                        {Number(order.quantity).toLocaleString()}
                      </td>

                      <td>
                        {order.order_date
                          ? new Date(order.order_date).toLocaleDateString()
                          : 'N/A'}
                      </td>

                      <td>
                        {order.original_promised_date
                          ? new Date(order.original_promised_date).toLocaleDateString()
                          : 'N/A'}
                      </td>

                      <td>
                        {eta
                          ? new Date(eta).toLocaleDateString()
                          : 'Not available'}
                      </td>

                      <td>
                        <span
                          className={`risk-badge ${
                            order.status === 'delivered'
                              ? 'risk-low'
                              : isPastEta
                                ? 'risk-high'
                                : 'risk-medium'
                          }`}
                        >
                          {order.status === 'delivered'
                            ? 'Delivered'
                            : isPastEta
                              ? 'Past ETA'
                              : 'Open'}
                        </span>
                      </td>
                    </tr>
                  )
                })}

                {filteredOrders.length === 0 && (
                  <tr>
                    <td colSpan={7} className="empty-state">
                      No matching orders found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>

          </div>
        )}

        <div className="order-footer">
          Showing {filteredOrders.length} of {orders.length} orders
        </div>

      </section>

      <div className="data-disclaimer">
        Production monitoring currently uses purchase order and delivery
        records. Detailed manufacturing-stage tracking will be integrated
        separately from production update records.
      </div>

    </div>
  )
}

export default Production