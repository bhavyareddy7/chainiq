import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'

import {
  Package,
  CheckCircle2,
  Clock,
  AlertTriangle,
  Search,
  RefreshCw,
  MapPin,
  CalendarDays,
  Activity,
  Plus,
  X,
  Filter,
  Truck,
  ChevronRight,
  CircleDot,
} from 'lucide-react'

import {
  getOrders,
  getShipmentDetails,
  addShipmentEvent,
} from './api'

import type {
  PurchaseOrder,
  ShipmentDetails,
} from './api'

import './App.css'

const FILTER_OPTIONS = [
  'All',
  'Open',
  'In Transit',
  'Dispatched',
  'Delivered',
  'Overdue',
] as const

type ShipmentFilter = typeof FILTER_OPTIONS[number]

const EVENT_OPTIONS = [
  'Processing',
  'Ready for dispatch',
  'Dispatched',
  'In transit',
  'Delivered',
]

function formatDate(value: string | null | undefined) {
  if (!value) return '—'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return '—'

  return date.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

function formatDateTime(value: string) {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return 'Unknown date'

  return date.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function ShipmentTracking() {
  const [orders, setOrders] = useState<PurchaseOrder[]>([])

  const [shipments, setShipments] = useState<
    Record<number, ShipmentDetails>
  >({})

  // Store only the selected ID.
  // This prevents stale order objects from showing incorrect details.
  const [selectedOrderId, setSelectedOrderId] =
    useState<number | null>(null)

  const [activeFilter, setActiveFilter] =
    useState<ShipmentFilter>('All')

  const [search, setSearch] = useState('')

  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')

  const [showEventForm, setShowEventForm] = useState(false)
  const [saving, setSaving] = useState(false)
  const [detailsLoading, setDetailsLoading] = useState(false)

  const [eventName, setEventName] = useState('Processing')

  const [eventTime, setEventTime] = useState(
    new Date(
      Date.now() - new Date().getTimezoneOffset() * 60000,
    ).toISOString().slice(0, 16),
  )

  const [eventSource, setEventSource] = useState('manual entry')
  const [eventNotes, setEventNotes] = useState('')

  // Always derive the selected order from the current orders array.
  const selectedOrder = useMemo(
    () =>
      orders.find(
        (order) => order.order_id === selectedOrderId,
      ) ?? null,
    [orders, selectedOrderId],
  )

  const selectedShipment = selectedOrderId !== null
    ? shipments[selectedOrderId]
    : undefined

  const events = selectedShipment?.events ?? []

  // Get the current shipment status.
  function getTrackingStatus(order: PurchaseOrder) {
    const shipment = shipments[order.order_id]?.shipment

    if (shipment?.current_status) {
      return shipment.current_status
    }

    return order.status || 'Open'
  }

  // Determine overdue orders.
  function isOverdue(order: PurchaseOrder) {
    if (order.status?.toLowerCase() === 'delivered') {
      return false
    }

    if (getTrackingStatus(order).toLowerCase() === 'delivered') {
      return false
    }

    const expectedDate =
      order.latest_eta || order.original_promised_date

    if (!expectedDate) return false

    const expected = new Date(expectedDate)

    if (Number.isNaN(expected.getTime())) return false

    const today = new Date()
    today.setHours(0, 0, 0, 0)

    expected.setHours(0, 0, 0, 0)

    return expected < today
  }

  // Load orders and shipment information.
  async function loadShipments(showRefresh = false) {
    try {
      if (showRefresh) {
        setRefreshing(true)
      } else {
        setLoading(true)
      }

      setError('')

      const orderData = await getOrders(200)

      // Clear previous details before loading the new records.
      setOrders(orderData)
      setShipments({})

      // Keep the selection valid after refresh.
      setSelectedOrderId((previousId) => {
        if (
          previousId !== null &&
          orderData.some((order) => order.order_id === previousId)
        ) {
          return previousId
        }

        return null
      })

      const shipmentResults: Record<number, ShipmentDetails> = {}

      // Fetch shipment details in batches of 10.
      for (let i = 0; i < orderData.length; i += 10) {
        const batch = orderData.slice(i, i + 10)

        const results = await Promise.all(
          batch.map(async (order) => {
            try {
              const details = await getShipmentDetails(order.order_id)

              return {
                orderId: order.order_id,
                details,
              }
            } catch {
              return null
            }
          }),
        )

        results.forEach((result) => {
          if (result) {
            shipmentResults[result.orderId] = result.details
          }
        })

        setShipments((previous) => ({
          ...previous,
          ...Object.fromEntries(
            results
              .filter(
                (
                  result,
                ): result is NonNullable<typeof result> =>
                  result !== null,
              )
              .map((result) => [
                result.orderId,
                result.details,
              ]),
          ),
        }))
      }

      setShipments(shipmentResults)

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load shipment information',
      )
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    loadShipments()
  }, [])

  // Filter and search orders.
  const filteredOrders = useMemo(() => {
    return orders.filter((order) => {
      const status = getTrackingStatus(order)

      const searchText = search.toLowerCase().trim()

      const matchesSearch =
        order.order_id.toString().includes(searchText) ||
        order.vendor_name?.toLowerCase().includes(searchText) ||
        status.toLowerCase().includes(searchText)

      if (!matchesSearch) return false

      switch (activeFilter) {
        case 'Open':
          return (
            order.status?.toLowerCase() === 'open' &&
            status.toLowerCase() !== 'delivered'
          )

        case 'In Transit':
          return status.toLowerCase() === 'in transit'

        case 'Dispatched':
          return status.toLowerCase() === 'dispatched'

        case 'Delivered':
          return (
            order.status?.toLowerCase() === 'delivered' ||
            status.toLowerCase() === 'delivered'
          )

        case 'Overdue':
          return isOverdue(order)

        default:
          return true
      }
    })
  }, [orders, shipments, search, activeFilter])

  // Calculate filter counts.
  const filterCounts = useMemo(() => {
    return {
      All: orders.length,

      Open: orders.filter(
        (order) =>
          order.status?.toLowerCase() === 'open' &&
          getTrackingStatus(order).toLowerCase() !== 'delivered',
      ).length,

      'In Transit': orders.filter(
        (order) =>
          getTrackingStatus(order).toLowerCase() === 'in transit',
      ).length,

      Dispatched: orders.filter(
        (order) =>
          getTrackingStatus(order).toLowerCase() === 'dispatched',
      ).length,

      Delivered: orders.filter(
        (order) =>
          order.status?.toLowerCase() === 'delivered' ||
          getTrackingStatus(order).toLowerCase() === 'delivered',
      ).length,

      Overdue: orders.filter((order) => isOverdue(order)).length,
    }
  }, [orders, shipments])

  // Select a shipment using its unique order ID.
  async function openShipment(order: PurchaseOrder) {
    setSelectedOrderId(order.order_id)
    setShowEventForm(false)
    setError('')

    if (shipments[order.order_id]) return

    try {
      setDetailsLoading(true)

      const details = await getShipmentDetails(order.order_id)

      setShipments((previous) => ({
        ...previous,
        [order.order_id]: details,
      }))
    } catch {
      setError('Unable to load the selected shipment details')
    } finally {
      setDetailsLoading(false)
    }
  }

  // Refresh selected shipment.
  async function refreshSelectedShipment() {
    if (!selectedOrderId) return

    const orderId = selectedOrderId

    try {
      const details = await getShipmentDetails(orderId)

      setShipments((previous) => ({
        ...previous,
        [orderId]: details,
      }))
    } catch {
      setError('Unable to refresh shipment details')
    }
  }

  // Save tracking event.
  async function saveEvent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!selectedOrderId) return

    const shipment = shipments[selectedOrderId]?.shipment

    if (!shipment) {
      setError(
        'No shipment record exists for this order. A tracking event cannot be added.',
      )
      return
    }

    try {
      setSaving(true)
      setError('')

      await addShipmentEvent(shipment.shipment_id, {
        event_name: eventName,
        event_timestamp: new Date(eventTime).toISOString(),
        event_source: eventSource,
        notes: eventNotes,
      })

      await refreshSelectedShipment()

      setShowEventForm(false)
      setEventName('Processing')

      setEventTime(
        new Date(
          Date.now() - new Date().getTimezoneOffset() * 60000,
        ).toISOString().slice(0, 16),
      )

      setEventSource('manual entry')
      setEventNotes('')

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to save tracking event',
      )
    } finally {
      setSaving(false)
    }
  }

  // KPI calculations.
  const totalOrders = orders.length

  const openOrders = filterCounts.Open
  const deliveredOrders = filterCounts.Delivered
  const overdueOrders = filterCounts.Overdue

  // Sort events chronologically.
  const sortedEvents = [...events].sort(
    (a, b) =>
      new Date(a.event_timestamp).getTime() -
      new Date(b.event_timestamp).getTime(),
  )

  return (
    <div className="page-container shipment-page">

      {/* PAGE HEADER */}

      <section className="shipment-page-heading">

        <div>
          <div className="shipment-eyebrow">
            <Activity size={15} />
            LOGISTICS CONTROL CENTER
          </div>

          <h1>Shipment Tracking</h1>

          <p>
            Monitor shipment movements, delivery progress and
            real-time tracking events.
          </p>
        </div>

        <button
          className="shipment-refresh-btn"
          onClick={() => loadShipments(true)}
          disabled={refreshing}
        >
          <RefreshCw
            size={16}
            className={refreshing ? 'shipment-spin' : ''}
          />
          {refreshing ? 'Refreshing...' : 'Refresh Data'}
        </button>

      </section>

      {/* ERROR MESSAGE */}

      {error && (
        <div className="shipment-error">
          <AlertTriangle size={18} />

          <span>{error}</span>

          <button
            onClick={() => setError('')}
            aria-label="Dismiss error"
          >
            <X size={17} />
          </button>
        </div>
      )}

      {/* KPI CARDS */}

      <section className="shipment-kpi-grid">

        <div className="shipment-kpi-card">
          <div className="shipment-kpi-top">
            <span>Total Shipments</span>
            <div className="shipment-kpi-icon blue">
              <Package size={21} />
            </div>
          </div>

          <h2>{loading ? '—' : totalOrders}</h2>
          <p>Purchase orders tracked</p>
        </div>

        <div className="shipment-kpi-card">
          <div className="shipment-kpi-top">
            <span>Open Shipments</span>
            <div className="shipment-kpi-icon orange">
              <Clock size={21} />
            </div>
          </div>

          <h2>{loading ? '—' : openOrders}</h2>
          <p>Awaiting completion</p>
        </div>

        <div className="shipment-kpi-card">
          <div className="shipment-kpi-top">
            <span>Delivered</span>
            <div className="shipment-kpi-icon green">
              <CheckCircle2 size={21} />
            </div>
          </div>

          <h2>{loading ? '—' : deliveredOrders}</h2>
          <p>Successfully delivered</p>
        </div>

        <div className="shipment-kpi-card">
          <div className="shipment-kpi-top">
            <span>Overdue</span>
            <div className="shipment-kpi-icon red">
              <AlertTriangle size={21} />
            </div>
          </div>

          <h2>{loading ? '—' : overdueOrders}</h2>
          <p>Require immediate attention</p>
        </div>

      </section>

      {/* SHIPMENT TABLE */}

      <section className="shipment-main-card">

        <div className="shipment-section-header">
          <div>
            <h2>Shipment Overview</h2>
            <p>
              Search, filter and manage your purchase order shipments.
            </p>
          </div>

          <div className="shipment-live-indicator">
            <span />
            Live database
          </div>
        </div>

        {/* SEARCH */}

        <div className="shipment-toolbar">

          <div className="shipment-search">
            <Search size={18} />

            <input
              type="text"
              placeholder="Search order ID, vendor or status..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />

            {search && (
              <button
                onClick={() => setSearch('')}
                aria-label="Clear search"
              >
                <X size={15} />
              </button>
            )}
          </div>

          <span className="shipment-result-count">
            {filteredOrders.length} results
          </span>

        </div>

        {/* FILTERS */}

        <div className="shipment-filters">
          {FILTER_OPTIONS.map((filter) => (
            <button
              key={filter}
              className={`shipment-filter-btn ${
                activeFilter === filter ? 'active' : ''
              }`}
              onClick={() => setActiveFilter(filter)}
            >
              {filter === 'All' && <Filter size={14} />}

              {filter}

              <span>{filterCounts[filter]}</span>
            </button>
          ))}
        </div>

        {/* TABLE */}

        <div className="shipment-table-wrapper">

          <table className="shipment-table">

            <thead>
              <tr>
                <th>ORDER ID</th>
                <th>VENDOR</th>
                <th>ORDER DATE</th>
                <th>EXPECTED DELIVERY</th>
                <th>TRACKING STATUS</th>
                <th>ACTION</th>
              </tr>
            </thead>

            <tbody>

              {loading ? (

                <tr>
                  <td colSpan={6} className="shipment-table-message">
                    <RefreshCw size={19} className="shipment-spin" />
                    Loading shipment records...
                  </td>
                </tr>

              ) : filteredOrders.length === 0 ? (

                <tr>
                  <td colSpan={6} className="shipment-table-message">
                    <Package size={27} />
                    <strong>No shipments found</strong>
                    <span>Try changing your search or filter.</span>
                  </td>
                </tr>

              ) : (

                filteredOrders.map((order) => {
                  const status = getTrackingStatus(order)
                  const overdue = isOverdue(order)

                  const selected =
                    selectedOrderId === order.order_id

                  return (
                    <tr
                      key={order.order_id}
                      className={selected ? 'shipment-selected-row' : ''}
                    >

                      <td>
                        <strong className="shipment-order-id">
                          #{order.order_id}
                        </strong>
                      </td>

                      <td>
                        <div className="shipment-vendor-cell">
                          <div className="shipment-vendor-avatar">
                            {order.vendor_name?.charAt(0) || 'V'}
                          </div>

                          <strong>{order.vendor_name}</strong>
                        </div>
                      </td>

                      <td>{formatDate(order.order_date)}</td>

                      <td>
                        {formatDate(
                          order.latest_eta ||
                          order.original_promised_date,
                        )}
                      </td>

                      <td>
                        <span
                          className={`shipment-status ${
                            overdue
                              ? 'status-overdue'
                              : status.toLowerCase().replace(/\s+/g, '-')
                          }`}
                        >
                          <span />
                          {overdue ? 'Overdue' : status}
                        </span>
                      </td>

                      <td>
                        <button
                          className={`shipment-view-btn ${
                            selected ? 'selected' : ''
                          }`}
                          onClick={() => openShipment(order)}
                        >
                          {selected ? 'Selected' : 'View Details'}
                          <ChevronRight size={15} />
                        </button>
                      </td>

                    </tr>
                  )
                })

              )}

            </tbody>

          </table>

        </div>

        <div className="shipment-table-footer">
          Showing <strong>{filteredOrders.length}</strong> of{' '}
          <strong>{orders.length}</strong> shipments
        </div>

      </section>

      {/* SELECTED SHIPMENT DETAILS */}

      {selectedOrder && (
        <section className="shipment-details-card">

          <div className="shipment-section-header">

            <div>
              <div className="shipment-eyebrow">
                SHIPMENT INFORMATION
              </div>

              <h2>
                Order #{selectedOrder.order_id}
              </h2>

              <p>{selectedOrder.vendor_name}</p>
            </div>

            <div className="shipment-details-header-actions">

              <button
                className="shipment-refresh-icon"
                onClick={refreshSelectedShipment}
                title="Refresh shipment details"
              >
                <RefreshCw size={17} />
              </button>

              <button
                className="shipment-close-btn"
                onClick={() => {
                  setSelectedOrderId(null)
                  setShowEventForm(false)
                }}
                aria-label="Close shipment details"
              >
                <X size={19} />
              </button>

            </div>

          </div>

          {detailsLoading ? (

            <div className="shipment-details-loading">
              <RefreshCw size={20} className="shipment-spin" />
              Loading shipment details...
            </div>

          ) : (

            <>
              {/* INFORMATION CARDS */}

              <div className="shipment-details-grid">

                <div className="shipment-detail-item">
                  <div className="shipment-detail-icon blue">
                    <Package size={19} />
                  </div>

                  <div>
                    <span>Order Quantity</span>
                    <strong>
                      {selectedOrder.quantity.toLocaleString()}
                    </strong>
                  </div>
                </div>

                <div className="shipment-detail-item">
                  <div className="shipment-detail-icon purple">
                    <Activity size={19} />
                  </div>

                  <div>
                    <span>Current Status</span>
                    <strong>
                      {getTrackingStatus(selectedOrder)}
                    </strong>
                  </div>
                </div>

                <div className="shipment-detail-item">
                  <div className="shipment-detail-icon orange">
                    <CalendarDays size={19} />
                  </div>

                  <div>
                    <span>Promised Date</span>
                    <strong>
                      {formatDate(
                        selectedOrder.original_promised_date,
                      )}
                    </strong>
                  </div>
                </div>

                <div className="shipment-detail-item">
                  <div className="shipment-detail-icon green">
                    <MapPin size={19} />
                  </div>

                  <div>
                    <span>Latest ETA</span>
                    <strong>
                      {formatDate(selectedOrder.latest_eta)}
                    </strong>
                  </div>
                </div>

              </div>

              {/* TIMELINE HEADER */}

              <div className="shipment-detail-actions">

                <div>
                  <h3>Tracking Timeline</h3>
                  <p>
                    {events.length} tracking events recorded
                  </p>
                </div>

                {selectedShipment?.shipment && (
                  <button
                    className="shipment-add-event-btn"
                    onClick={() => setShowEventForm(!showEventForm)}
                  >
                    {showEventForm ? (
                      <X size={16} />
                    ) : (
                      <Plus size={16} />
                    )}

                    {showEventForm
                      ? 'Close Form'
                      : 'Add Tracking Event'}
                  </button>
                )}

              </div>

              {/* EVENT FORM */}

              {showEventForm && (
                <form
                  className="shipment-event-form"
                  onSubmit={saveEvent}
                >

                  <div className="event-form-header">
                    <div>
                      <h3>Record Tracking Event</h3>
                      <p>
                        Add a new shipment progress update.
                      </p>
                    </div>
                  </div>

                  <div className="event-form-grid">

                    <div className="form-group">
                      <label>Event Status</label>

                      <select
                        value={eventName}
                        onChange={(event) =>
                          setEventName(event.target.value)
                        }
                      >
                        {EVENT_OPTIONS.map((event) => (
                          <option key={event} value={event}>
                            {event}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="form-group">
                      <label>Event Date and Time</label>

                      <input
                        type="datetime-local"
                        value={eventTime}
                        onChange={(event) =>
                          setEventTime(event.target.value)
                        }
                        required
                      />
                    </div>

                    <div className="form-group">
                      <label>Event Source</label>

                      <select
                        value={eventSource}
                        onChange={(event) =>
                          setEventSource(event.target.value)
                        }
                      >
                        <option value="manual entry">
                          Manual Entry
                        </option>

                        <option value="supplier">
                          Supplier
                        </option>

                        <option value="carrier">
                          Carrier
                        </option>
                      </select>
                    </div>

                    <div className="form-group">
                      <label>Notes</label>

                      <input
                        type="text"
                        placeholder="Enter event notes..."
                        value={eventNotes}
                        onChange={(event) =>
                          setEventNotes(event.target.value)
                        }
                      />
                    </div>

                  </div>

                  <div className="event-form-actions">

                    <button
                      type="button"
                      className="shipment-cancel-btn"
                      onClick={() => setShowEventForm(false)}
                    >
                      Cancel
                    </button>

                    <button
                      type="submit"
                      className="shipment-add-event-btn"
                      disabled={saving}
                    >
                      {saving ? (
                        <>
                          <RefreshCw
                            size={15}
                            className="shipment-spin"
                          />
                          Saving...
                        </>
                      ) : (
                        <>
                          <CheckCircle2 size={16} />
                          Save Tracking Event
                        </>
                      )}
                    </button>

                  </div>

                </form>
              )}

              {/* TIMELINE */}

              <div className="shipment-timeline">

                {sortedEvents.length > 0 ? (

                  sortedEvents.map((event, index) => (
                    <div
                      className="shipment-timeline-item"
                      key={`${event.event_timestamp}-${index}`}
                    >

                      <div className="shipment-timeline-track">

                        <div className="shipment-timeline-marker">
                          {index === sortedEvents.length - 1 ? (
                            <CircleDot size={17} />
                          ) : (
                            <CheckCircle2 size={17} />
                          )}
                        </div>

                        {index !== sortedEvents.length - 1 && (
                          <div className="shipment-timeline-line" />
                        )}

                      </div>

                      <div className="shipment-timeline-content">

                        <div className="shipment-timeline-title">
                          <h4>{event.event_name}</h4>

                          {index === sortedEvents.length - 1 && (
                            <span className="shipment-latest-tag">
                              Latest Update
                            </span>
                          )}
                        </div>

                        <p>
                          {formatDateTime(event.event_timestamp)}
                        </p>

                        <span className="shipment-event-source">
                          <Truck size={13} />
                          Source: {event.event_source}
                        </span>

                      </div>

                    </div>
                  ))

                ) : (

                  <div className="shipment-no-events">
                    <Clock size={27} />

                    <strong>No tracking events yet</strong>

                    <p>
                      Shipment progress updates will appear here
                      when events are recorded.
                    </p>
                  </div>

                )}

              </div>
            </>
          )}

        </section>
      )}

    </div>
  )
}

export default ShipmentTracking