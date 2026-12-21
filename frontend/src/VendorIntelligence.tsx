import { useEffect, useMemo, useState } from 'react'
import {
  Search,
  RefreshCw,
  Building2,
  ShieldCheck,
  AlertTriangle,
  TrendingDown,
} from 'lucide-react'

import { getVendors } from './api'
import type { Vendor } from './api'

function VendorIntelligence() {
  const [vendors, setVendors] = useState<Vendor[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [riskFilter, setRiskFilter] = useState('all')

  async function loadVendors() {
    try {
      setLoading(true)
      setError('')

      const data = await getVendors()
      setVendors(data)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load vendors',
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadVendors()
  }, [])

  const highRisk = vendors.filter(
    (vendor) => vendor.risk_band?.toLowerCase() === 'high',
  ).length

  const mediumRisk = vendors.filter(
    (vendor) => vendor.risk_band?.toLowerCase() === 'medium',
  ).length

  const lowRisk = vendors.filter(
    (vendor) => vendor.risk_band?.toLowerCase() === 'low',
  ).length

  const filteredVendors = useMemo(() => {
    const query = search.toLowerCase()

    return vendors.filter((vendor) => {
      const matchesSearch =
        vendor.vendor_name.toLowerCase().includes(query) ||
        vendor.location.toLowerCase().includes(query) ||
        vendor.category.toLowerCase().includes(query) ||
        vendor.vendor_id.toString().includes(query)

      const matchesRisk =
        riskFilter === 'all' ||
        vendor.risk_band?.toLowerCase() === riskFilter

      return matchesSearch && matchesRisk
    })
  }, [vendors, search, riskFilter])

  function riskClass(risk: string | null) {
    switch (risk?.toLowerCase()) {
      case 'high':
        return 'risk-high'
      case 'medium':
        return 'risk-medium'
      case 'low':
        return 'risk-low'
      default:
        return 'risk-unknown'
    }
  }

  return (
    <div className="page-container">
      <section className="page-heading">
        <div>
          <div className="eyebrow">
            <span className="status-dot" />
            SUPPLIER PERFORMANCE & RISK
          </div>

          <h1>Vendor Intelligence</h1>

          <p>
            Evaluate supplier reliability, delivery performance and
            operational risk.
          </p>
        </div>

        <button
          className="refresh-button"
          onClick={loadVendors}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Refresh Vendors
        </button>
      </section>

      <section className="stats-grid">
        <div className="stat-card">
          <div className="stat-icon">
            <Building2 size={20} />
          </div>
          <div className="stat-label">Total Vendors</div>
          <div className="stat-value">{vendors.length}</div>
          <div className="stat-caption">Registered suppliers</div>
        </div>

        <div className="stat-card">
          <div className="stat-icon">
            <AlertTriangle size={20} />
          </div>
          <div className="stat-label">High Risk</div>
          <div className="stat-value">{highRisk}</div>
          <div className="stat-caption">Require closer monitoring</div>
        </div>

        <div className="stat-card">
          <div className="stat-icon">
            <TrendingDown size={20} />
          </div>
          <div className="stat-label">Medium Risk</div>
          <div className="stat-value">{mediumRisk}</div>
          <div className="stat-caption">Performance needs attention</div>
        </div>

        <div className="stat-card">
          <div className="stat-icon">
            <ShieldCheck size={20} />
          </div>
          <div className="stat-label">Low Risk</div>
          <div className="stat-value">{lowRisk}</div>
          <div className="stat-caption">Lower observed delivery risk</div>
        </div>
      </section>

      <section className="panel vendor-panel">
        <div className="panel-header">
          <div>
            <h2>Supplier Risk Register</h2>
            <p>Search and review supplier performance records.</p>
          </div>

          <span className="record-count">
            {filteredVendors.length} vendors
          </span>
        </div>

        <div className="order-toolbar">
          <div className="order-search">
            <Search size={17} />
            <input
              type="text"
              placeholder="Search vendor, location or category..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <select
            className="order-filter"
            value={riskFilter}
            onChange={(event) => setRiskFilter(event.target.value)}
          >
            <option value="all">All risk levels</option>
            <option value="high">High risk</option>
            <option value="medium">Medium risk</option>
            <option value="low">Low risk</option>
          </select>
        </div>

        {error && (
          <div className="error-message">
            {error}
          </div>
        )}

        {loading ? (
          <div className="loading-state">
            Loading vendor intelligence...
          </div>
        ) : (
          <div className="table-container">
            <table className="vendor-table">
              <thead>
                <tr>
                  <th>Vendor</th>
                  <th>Location</th>
                  <th>Category</th>
                  <th>Orders</th>
                  <th>On-time Rate</th>
                  <th>Avg. Delay</th>
                  <th>Risk Level</th>
                  <th>Confidence</th>
                </tr>
              </thead>

              <tbody>
                {filteredVendors.map((vendor) => (
                  <tr key={vendor.vendor_id}>
                    <td>
                      <div className="vendor-name">
                        {vendor.vendor_name}
                      </div>
                      <div className="vendor-id">
                        ID: {vendor.vendor_id}
                      </div>
                    </td>

                    <td>{vendor.location}</td>

                    <td>{vendor.category}</td>

                    <td>{vendor.order_count ?? 0}</td>

                    <td>
                      {vendor.on_time_rate !== null
                        ? `${Number(vendor.on_time_rate).toFixed(1)}%`
                        : 'N/A'}
                    </td>

                    <td>
                      {vendor.average_delay !== null
                        ? `${Number(vendor.average_delay).toFixed(1)} days`
                        : 'N/A'}
                    </td>

                    <td>
                      <span
                        className={`risk-badge ${riskClass(vendor.risk_band)}`}
                      >
                        {vendor.risk_band ?? 'Not rated'}
                      </span>
                    </td>

                    <td>
                      {vendor.history_confidence ?? 'Insufficient data'}
                    </td>
                  </tr>
                ))}

                {filteredVendors.length === 0 && (
                  <tr>
                    <td colSpan={8} className="empty-state">
                      No matching vendors found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        <div className="order-footer">
          Showing {filteredVendors.length} of {vendors.length} vendors
        </div>
      </section>

      <div className="data-disclaimer">
        Vendor risk indicators are calculated from the available historical
        delivery records. Limited order history may reduce confidence.
        Current project records use synthetic demonstration data.
      </div>
    </div>
  )
}

export default VendorIntelligence