import { useEffect, useMemo, useState } from 'react'
import './DecisionSupport.css'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  RefreshCw,
  ShieldCheck,
  Truck,
  Package,
  Save,
  ArrowRight,
  CalendarDays,
  Activity,
  Sparkles,
  Building2,
  History,
  Eye,
  Pencil,
  Trash2,
  X,
} from 'lucide-react'

import './DecisionSupport.css'

type Strategy =
  | 'Continue current order'
  | 'Revised commitment'
  | 'Partial delivery'
  | 'Alternative vendors'

type DecisionStatus =
  | 'Planned'
  | 'In Progress'
  | 'Completed'
  | 'Cancelled'

type Order = {
  order_id: number
  vendor_name: string
  status?: string
}

type Alternative = {
  vendor_name?: string
  available_quantity?: number
  share_of_order_pct?: number
  quoted_cost?: number
  quoted_unit_cost?: number
  estimated_lead_time_days?: number
  reliability?: string | number
}

type Decision = {
  order: {
    order_id: number
    vendor_name: string
    quantity: number
    unit_cost: number
    original_promised_date: string | null
    latest_eta: string | null
    days_vs_promised: number | null
    actual_delivery_date: string | null
    shipment_status: string | null
  }
  alerts: string[]
  option_1_continue: {
    latest_eta: string | null
    expected_delay_days: number | null
    vendor_evidence: string
    extra_cost: string
  }
  option_2_revised_commitment: {
    current_revised_eta: string | null
    supplier_confirmation_status: string
  }
  option_3_partial_delivery: {
    quantity_completed?: number
    remaining_quantity?: number
    reported_status?: string
    delay_reason?: string
    note?: string
    split_shipment_cost?: string
  }
  option_4_alternatives: Alternative[]
  note: string
  data: string
}

type DecisionHistoryRecord = {
  decision_id: number
  order_id: number
  options_compared?: string | null
  recommendation?: string | null
  employee_decision?: string | null
  decision_reason?: string | null
  planned_action_date?: string | null
  decision_status?: DecisionStatus
  final_outcome?: string | null
  created_at?: string | null
  updated_at?: string | null
}

type DecisionForm = {
  selected_strategy: Strategy | ''
  employee_decision: string
  decision_reason: string
  planned_action_date: string
  decision_status: DecisionStatus
}

const API = '/api'

const STRATEGIES: Strategy[] = [
  'Continue current order',
  'Revised commitment',
  'Partial delivery',
  'Alternative vendors',
]

const STATUSES: DecisionStatus[] = [
  'Planned',
  'In Progress',
  'Completed',
  'Cancelled',
]

const EMPTY_FORM: DecisionForm = {
  selected_strategy: '',
  employee_decision: '',
  decision_reason: '',
  planned_action_date: '',
  decision_status: 'Planned',
}

function strategyDescription(
  strategy: Strategy,
  decision: Decision,
): string {
  const vendor = decision.order.vendor_name

  switch (strategy) {
    case 'Continue current order':
      return `Continue purchase order #${decision.order.order_id} with ${vendor}. Monitor shipment progress and obtain regular delivery updates.`

    case 'Revised commitment':
      return `Request written confirmation of a revised delivery date from ${vendor}. Monitor the updated commitment and escalate if it is missed.`

    case 'Partial delivery':
      return `Request immediate dispatch of completed inventory from ${vendor}, with a confirmed delivery schedule for the remaining balance.`

    case 'Alternative vendors':
      return `Evaluate alternative suppliers for purchase order #${decision.order.order_id}. Compare available inventory, pricing, reliability and lead time before switching.`
  }
}

function formatDate(value: string | null | undefined) {
  if (!value) return 'Not available'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return value

  return date.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

function formatDateTime(value: string | null | undefined) {
  if (!value) return 'Not available'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return value

  return date.toLocaleString('en-IN')
}

function calculateDelay(
  promised: string | null,
  eta: string | null,
): number | null {
  if (!promised || !eta) return null

  const promisedDate = new Date(promised)
  const etaDate = new Date(eta)

  if (
    Number.isNaN(promisedDate.getTime()) ||
    Number.isNaN(etaDate.getTime())
  ) {
    return null
  }

  const start = Date.UTC(
    promisedDate.getUTCFullYear(),
    promisedDate.getUTCMonth(),
    promisedDate.getUTCDate(),
  )

  const end = Date.UTC(
    etaDate.getUTCFullYear(),
    etaDate.getUTCMonth(),
    etaDate.getUTCDate(),
  )

  return Math.round((end - start) / 86400000)
}

function formatCurrency(value: number | undefined) {
  if (value === undefined || value === null) return 'Not available'

  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(value)
}

function riskLevel(value: string | number | undefined) {
  const valueText = String(value ?? '').toLowerCase()

  if (valueText.includes('high')) return 'high'
  if (valueText.includes('medium')) return 'medium'
  if (valueText.includes('low')) return 'low'

  return 'unknown'
}

function getErrorMessage(data: any, fallback: string) {
  if (typeof data?.detail === 'string') return data.detail
  if (typeof data?.message === 'string') return data.message

  return fallback
}

export default function DecisionSupport() {
  const [orders, setOrders] = useState<Order[]>([])
  const [selectedOrderId, setSelectedOrderId] = useState<number | null>(null)
  const [decision, setDecision] = useState<Decision | null>(null)

  const [form, setForm] = useState<DecisionForm>(EMPTY_FORM)

  const [history, setHistory] = useState<DecisionHistoryRecord[]>([])
  const [historyError, setHistoryError] = useState('')

  const [loadingOrders, setLoadingOrders] = useState(true)
  const [loadingDecision, setLoadingDecision] = useState(false)
  const [loadingHistory, setLoadingHistory] = useState(false)
  const [saving, setSaving] = useState(false)

  const [editingId, setEditingId] = useState<number | null>(null)
  const [viewingRecord, setViewingRecord] =
    useState<DecisionHistoryRecord | null>(null)

  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const selectedStrategy = form.selected_strategy

  // --------------------------------------------------
  // LOAD OPEN PURCHASE ORDERS
  // --------------------------------------------------

  async function loadOrders() {
    try {
      setLoadingOrders(true)
      setError('')

      const response = await fetch(
        `${API}/orders?status=open&limit=200`,
      )

      if (!response.ok) {
        throw new Error(
          `Could not load orders. API error: ${response.status}`,
        )
      }

      const data = await response.json()
      const orderList = Array.isArray(data)
        ? data
        : data.orders || []

      setOrders(orderList)

      if (orderList.length > 0) {
        setSelectedOrderId((current) =>
          current && orderList.some(
            (order: Order) => order.order_id === current,
          )
            ? current
            : orderList[0].order_id,
        )
      } else {
        setSelectedOrderId(null)
        setDecision(null)
        setHistory([])
        setForm(EMPTY_FORM)
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load purchase orders',
      )
    } finally {
      setLoadingOrders(false)
    }
  }

  // --------------------------------------------------
  // LOAD DECISION SUPPORT ANALYSIS
  // --------------------------------------------------

  async function loadDecision(orderId: number) {
    try {
      setLoadingDecision(true)
      setError('')
      setMessage('')
      setDecision(null)
      setEditingId(null)
      setViewingRecord(null)
      setForm(EMPTY_FORM)

      const response = await fetch(
        `${API}/orders/${orderId}/decision-support`,
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(data, 'Unable to load decision support'),
        )
      }

      setDecision(data)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to load decision support',
      )
    } finally {
      setLoadingDecision(false)
    }
  }

  // --------------------------------------------------
  // LOAD SAVED DECISION HISTORY
  // --------------------------------------------------

  async function loadHistory(orderId: number) {
    try {
      setLoadingHistory(true)
      setHistoryError('')

      const response = await fetch(
        `${API}/orders/${orderId}/decisions`,
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(data, 'Unable to load decision history'),
        )
      }

      setHistory(
        Array.isArray(data)
          ? data
          : data.decisions || [],
      )
    } catch (err) {
      setHistory([])
      setHistoryError(
        err instanceof Error
          ? err.message
          : 'Unable to load decision history',
      )
    } finally {
      setLoadingHistory(false)
    }
  }

  // --------------------------------------------------
  // SELECT A PROCUREMENT STRATEGY
  // --------------------------------------------------

  function chooseStrategy(strategy: Strategy) {
    if (!decision || saving || editingId !== null) return

    setForm((current) => ({
      ...current,
      selected_strategy: strategy,
      employee_decision: strategyDescription(strategy, decision),
    }))

    setError('')
    setMessage('')
  }

  function updateForm<K extends keyof DecisionForm>(
    field: K,
    value: DecisionForm[K],
  ) {
    setForm((current) => ({
      ...current,
      [field]: value,
    }))
  }

  // --------------------------------------------------
  // RESET DECISION FORM
  // --------------------------------------------------

  function resetForm() {
    setForm(EMPTY_FORM)
    setEditingId(null)
    setError('')
    setMessage('')
  }

  // --------------------------------------------------
  // SAVE OR UPDATE A BUYER DECISION
  // --------------------------------------------------

  async function saveDecision() {
    if (!selectedOrderId || !selectedStrategy) {
      setError('Please select one of the four response strategies first.')
      return
    }

    if (form.employee_decision.trim().length < 3) {
      setError('Please enter a decision of at least 3 characters.')
      return
    }

    if (form.decision_reason.trim().length > 5000) {
      setError('Decision reason cannot exceed 5000 characters.')
      return
    }

    try {
      setSaving(true)
      setError('')
      setMessage('')

      const payload = {
        selected_strategy: selectedStrategy,
        employee_decision: form.employee_decision.trim(),
        recommendation: selectedStrategy,
        options_compared: STRATEGIES.join('; '),
        decision_reason: form.decision_reason.trim() || null,
        planned_action_date: form.planned_action_date || null,
        decision_status: form.decision_status,
      }

      const isEditing = editingId !== null

      const endpoint = isEditing
        ? `${API}/orders/${selectedOrderId}/decisions/${editingId}`
        : `${API}/orders/${selectedOrderId}/decisions`

      const response = await fetch(endpoint, {
        method: isEditing ? 'PUT' : 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(
            data,
            `Could not ${isEditing ? 'update' : 'save'} decision. API error: ${response.status}`,
          ),
        )
      }

      setMessage(
        isEditing
          ? `Decision #${editingId} updated successfully.`
          : `Decision saved successfully. Reference: ${data.decision_id}`,
      )

      setForm(EMPTY_FORM)
      setEditingId(null)

      await loadHistory(selectedOrderId)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to save decision',
      )
    } finally {
      setSaving(false)
    }
  }

  // --------------------------------------------------
  // VIEW A SAVED DECISION
  // --------------------------------------------------

  async function viewDecision(record: DecisionHistoryRecord) {
    if (!selectedOrderId) return

    try {
      setError('')

      const response = await fetch(
        `${API}/orders/${selectedOrderId}/decisions/${record.decision_id}`,
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(data, 'Unable to view decision'),
        )
      }

      setViewingRecord(data.decision)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to view saved decision',
      )
    }
  }

  // --------------------------------------------------
  // EDIT A SAVED DECISION
  // --------------------------------------------------

  async function editDecision(record: DecisionHistoryRecord) {
    if (!selectedOrderId) return

    try {
      setError('')
      setMessage('')

      const response = await fetch(
        `${API}/orders/${selectedOrderId}/decisions/${record.decision_id}`,
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(data, 'Unable to load decision for editing'),
        )
      }

      const saved: DecisionHistoryRecord = data.decision

      const strategy = STRATEGIES.includes(
        saved.recommendation as Strategy,
      )
        ? saved.recommendation as Strategy
        : ''

      setForm({
        selected_strategy: strategy,
        employee_decision: saved.employee_decision || '',
        decision_reason: saved.decision_reason || '',
        planned_action_date: saved.planned_action_date
          ? String(saved.planned_action_date).slice(0, 10)
          : '',
        decision_status: saved.decision_status || 'Planned',
      })

      setEditingId(saved.decision_id)
      setViewingRecord(null)

      setMessage(
        `Editing decision #${saved.decision_id}. Update the fields and save your changes.`,
      )

      document.getElementById('buyer-decision-workspace')?.scrollIntoView({
        behavior: 'smooth',
        block: 'start',
      })
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to edit saved decision',
      )
    }
  }

  // --------------------------------------------------
  // SOFT DELETE A SAVED DECISION
  // --------------------------------------------------

  async function deleteDecision(record: DecisionHistoryRecord) {
    if (!selectedOrderId) return

    const confirmed = window.confirm(
      `Delete decision #${record.decision_id} from the active decision history?\n\nThe audit record will be preserved in the database.`,
    )

    if (!confirmed) return

    try {
      setError('')
      setMessage('')

      const response = await fetch(
        `${API}/orders/${selectedOrderId}/decisions/${record.decision_id}`,
        {
          method: 'DELETE',
        },
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(
          getErrorMessage(data, 'Unable to delete decision'),
        )
      }

      if (editingId === record.decision_id) {
        resetForm()
      }

      if (viewingRecord?.decision_id === record.decision_id) {
        setViewingRecord(null)
      }

      setMessage(
        `Decision #${record.decision_id} removed from active history. Audit record preserved.`,
      )

      await loadHistory(selectedOrderId)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to delete saved decision',
      )
    }
  }

  // --------------------------------------------------
  // INITIAL LOAD
  // --------------------------------------------------

  useEffect(() => {
    loadOrders()
  }, [])

  useEffect(() => {
    if (selectedOrderId !== null) {
      loadDecision(selectedOrderId)
      loadHistory(selectedOrderId)
    }
  }, [selectedOrderId])

  // --------------------------------------------------
  // DERIVED ANALYTICS
  // --------------------------------------------------

  const delay = useMemo(() => {
    if (!decision) return null

    return calculateDelay(
      decision.order.original_promised_date,
      decision.order.latest_eta,
    )
  }, [decision])

  const completed =
    decision?.option_3_partial_delivery.quantity_completed ?? 0

  const remaining =
    decision?.option_3_partial_delivery.remaining_quantity ?? 0

  const completionPercentage = decision?.order.quantity
    ? Math.min(
        100,
        Math.max(
          0,
          (completed / decision.order.quantity) * 100,
        ),
      )
    : 0

  const recommendation = useMemo(() => {
    if (!decision) return null

    if (remaining > 0 && completed > 0) {
      return {
        title: 'Evaluate partial delivery',
        description:
          'Inventory has already been partially completed. Confirm whether available quantity can be dispatched immediately while securing a firm commitment for the balance.',
        reason: 'Partial fulfillment data is available',
      }
    }

    if (delay !== null && delay > 0) {
      return {
        title: 'Request a confirmed revised commitment',
        description:
          'The latest estimated arrival is later than the original promised date. Obtain written supplier confirmation and monitor the revised delivery commitment.',
        reason: `${delay} days later than original commitment`,
      }
    }

    return {
      title: 'Continue monitoring the order',
      description:
        'No positive delay is established from the available dates. Continue monitoring supplier updates and validate the delivery commitment.',
        reason: 'No confirmed date-based delay',
    }
  }, [decision, delay, remaining, completed])

  const selectedOrder = orders.find(
    (order) => order.order_id === selectedOrderId,
  )

  // --------------------------------------------------
  // PAGE
  // --------------------------------------------------

  return (
    <div className="page-container decision-page">

      {/* PAGE HEADER */}

      <div className="decision-hero">
        <div>
          <span className="decision-eyebrow">
            INTELLIGENCE / PROCUREMENT / DECISION ENGINE
          </span>

          <h1>Decision Intelligence</h1>

          <p>
            Turn supplier disruptions into informed procurement decisions.
            Compare response strategies and maintain buyer control.
          </p>
        </div>

        <button
          className="decision-refresh"
          onClick={loadOrders}
          disabled={loadingOrders}
        >
          <RefreshCw
            size={16}
            className={loadingOrders ? 'decision-spin' : ''}
          />
          Refresh intelligence
        </button>
      </div>

      {/* NOTIFICATIONS */}

      {error && (
        <div className="decision-message decision-error">
          <AlertTriangle size={18} />
          {error}
        </div>
      )}

      {message && (
        <div className="decision-message decision-success">
          <CheckCircle2 size={18} />
          {message}
        </div>
      )}

      {/* ORDER SELECTOR */}

      <section className="decision-selector">
        <div>
          <span className="decision-label">
            ACTIVE PURCHASE ORDER
          </span>

          <select
            id="decision-order"
            value={selectedOrderId ?? ''}
            onChange={(event) =>
              setSelectedOrderId(
                event.target.value
                  ? Number(event.target.value)
                  : null,
              )
            }
            disabled={loadingOrders || orders.length === 0}
          >
            {orders.length === 0 && (
              <option value="">
                No open orders available
              </option>
            )}

            {orders.map((order) => (
              <option
                key={order.order_id}
                value={order.order_id}
              >
                Order #{order.order_id} — {order.vendor_name}
              </option>
            ))}
          </select>
        </div>

        <div className="decision-order-badge">
          <Activity size={17} />
          {selectedOrder
            ? `ORDER #${selectedOrder.order_id}`
            : 'NO ORDER'}
        </div>
      </section>

      {/* LOADING AND EMPTY STATES */}

      {loadingOrders || loadingDecision ? (
        <div className="decision-loading">
          <RefreshCw size={24} className="decision-spin" />
          <span>
            Analyzing procurement intelligence...
          </span>
        </div>
      ) : !decision ? (
        <div className="decision-empty">
          <ShieldCheck size={36} />
          <h3>No decision data available</h3>
          <p>
            Select an open purchase order to view its recommendations.
          </p>
        </div>
      ) : (
        <>

          {/* ORDER OVERVIEW */}

          <section className="decision-overview">

            <div className="decision-section-title">
              <div>
                <span className="decision-eyebrow">
                  ORDER OVERVIEW
                </span>

                <h2>Procurement at a glance</h2>
              </div>

              <span className="decision-live-badge">
                <span />
                LIVE DATA
              </span>
            </div>

            <div className="decision-metrics">

              <article className="decision-metric">
                <div className="decision-metric-icon blue">
                  <Package size={20} />
                </div>

                <span>Purchase order</span>
                <strong>
                  #{decision.order.order_id}
                </strong>

                <small>
                  {decision.order.vendor_name}
                </small>
              </article>

              <article className="decision-metric">
                <div className="decision-metric-icon purple">
                  <Building2 size={20} />
                </div>

                <span>Order quantity</span>

                <strong>
                  {Number(
                    decision.order.quantity,
                  ).toLocaleString('en-IN')}
                </strong>

                <small>Units ordered</small>
              </article>

              <article className="decision-metric">
                <div className="decision-metric-icon cyan">
                  <CalendarDays size={20} />
                </div>

                <span>Promised date</span>

                <strong className="decision-date">
                  {formatDate(
                    decision.order.original_promised_date,
                  )}
                </strong>

                <small>Original commitment</small>
              </article>

              <article className="decision-metric">
                <div className="decision-metric-icon orange">
                  <Truck size={20} />
                </div>

                <span>Latest ETA</span>

                <strong className="decision-date">
                  {formatDate(decision.order.latest_eta)}
                </strong>

                <small>
                  {decision.order.shipment_status ||
                    'Status unavailable'}
                </small>
              </article>

            </div>
          </section>

          {/* DELIVERY RISK */}

          <section className="decision-risk-banner">

            <div className="decision-risk-icon">
              <AlertTriangle size={23} />
            </div>

            <div className="decision-risk-content">
              <span className="decision-eyebrow">
                DELIVERY RISK ASSESSMENT
              </span>

              <h2>
                {delay === null
                  ? 'Delivery timing needs validation'
                  : delay > 0
                    ? `${delay} day${delay === 1 ? '' : 's'} beyond original commitment`
                    : delay < 0
                      ? `${Math.abs(delay)} days ahead of original commitment`
                      : 'On the original promised date'}
              </h2>

              <p>
                {decision.alerts?.length
                  ? decision.alerts.join(' • ')
                  : 'No operational alerts reported for this order.'}
              </p>
            </div>

            <div className="decision-risk-status">
              <span
                className={`decision-risk-pill ${
                  delay !== null && delay > 0
                    ? 'risk-high'
                    : 'risk-low'
                }`}
              >
                {delay !== null && delay > 0
                  ? 'ATTENTION'
                  : 'MONITOR'}
              </span>
            </div>

          </section>

          {/* SYSTEM RECOMMENDATION */}

          <section className="decision-recommendation">

            <div className="decision-recommendation-icon">
              <Sparkles size={23} />
            </div>

            <div className="decision-recommendation-body">
              <span className="decision-eyebrow">
                RULE-BASED DECISION GUIDANCE
              </span>

              <h2>{recommendation?.title}</h2>

              <p>{recommendation?.description}</p>

              <small>
                Evidence: {recommendation?.reason}
              </small>
            </div>

            <div className="decision-advisory-tag">
              ADVISORY ONLY
            </div>

          </section>

          {/* STRATEGY COMPARISON */}

          <section className="decision-section">

            <div className="decision-section-title">
              <div>
                <span className="decision-eyebrow">
                  RESPONSE STRATEGIES
                </span>

                <h2>Compare your options</h2>

                <p>
                  Review the available procurement responses.
                  Select one strategy to prepare your buyer decision.
                </p>
              </div>
            </div>

            <div className="decision-options-grid">

              {/* STRATEGY 1 */}

              <article
                className={`decision-option ${
                  selectedStrategy === 'Continue current order'
                    ? 'decision-option-selected'
                    : ''
                }`}
                role="button"
                tabIndex={0}
                aria-pressed={
                  selectedStrategy === 'Continue current order'
                }
                onClick={() =>
                  chooseStrategy('Continue current order')
                }
                onKeyDown={(event) => {
                  if (
                    event.key === 'Enter' ||
                    event.key === ' '
                  ) {
                    event.preventDefault()
                    chooseStrategy('Continue current order')
                  }
                }}
              >
                <div className="decision-option-top">
                  <span className="decision-option-number">
                    01
                  </span>

                  <span className="decision-option-icon">
                    <Truck size={21} />
                  </span>
                </div>

                <h3>Continue current order</h3>

                <p>
                  Maintain the existing supplier arrangement
                  and monitor delivery progress.
                </p>

                <div className="decision-detail">
                  <span>Latest ETA</span>

                  <strong>
                    {formatDate(
                      decision.option_1_continue.latest_eta,
                    )}
                  </strong>
                </div>

                <div className="decision-detail">
                  <span>Expected delay</span>

                  <strong>
                    {delay === null
                      ? 'Unknown'
                      : `${delay} days`}
                  </strong>
                </div>

                <div className="decision-detail">
                  <span>Vendor evidence</span>

                  <strong>
                    {decision.option_1_continue.vendor_evidence}
                  </strong>
                </div>

                <div className="decision-detail">
                  <span>Additional cost</span>

                  <strong>
                    {decision.option_1_continue.extra_cost}
                  </strong>
                </div>

                <span className="decision-option-footer">
                  {selectedStrategy === 'Continue current order'
                    ? '✓ SELECTED'
                    : 'SELECT TO CHOOSE'}
                </span>
              </article>

              {/* STRATEGY 2 */}

              <article
                className={`decision-option ${
                  selectedStrategy === 'Revised commitment'
                    ? 'decision-option-selected'
                    : ''
                }`}
                role="button"
                tabIndex={0}
                aria-pressed={
                  selectedStrategy === 'Revised commitment'
                }
                onClick={() =>
                  chooseStrategy('Revised commitment')
                }
                onKeyDown={(event) => {
                  if (
                    event.key === 'Enter' ||
                    event.key === ' '
                  ) {
                    event.preventDefault()
                    chooseStrategy('Revised commitment')
                  }
                }}
              >
                <div className="decision-option-top">
                  <span className="decision-option-number">
                    02
                  </span>

                  <span className="decision-option-icon">
                    <Clock size={21} />
                  </span>
                </div>

                <h3>Revised commitment</h3>

                <p>
                  Obtain a revised delivery commitment and
                  written supplier confirmation.
                </p>

                <div className="decision-detail">
                  <span>Revised ETA</span>

                  <strong>
                    {formatDate(
                      decision.option_2_revised_commitment.current_revised_eta,
                    )}
                  </strong>
                </div>

                <div className="decision-detail">
                  <span>Confirmation</span>

                  <strong>
                    {decision.option_2_revised_commitment.supplier_confirmation_status}
                  </strong>
                </div>

                <span className="decision-option-footer">
                  {selectedStrategy === 'Revised commitment'
                    ? '✓ SELECTED'
                    : 'SELECT TO CHOOSE'}
                </span>
              </article>

              {/* STRATEGY 3 */}

              <article
                className={`decision-option ${
                  selectedStrategy === 'Partial delivery'
                    ? 'decision-option-selected'
                    : ''
                }`}
                role="button"
                tabIndex={0}
                aria-pressed={
                  selectedStrategy === 'Partial delivery'
                }
                onClick={() =>
                  chooseStrategy('Partial delivery')
                }
                onKeyDown={(event) => {
                  if (
                    event.key === 'Enter' ||
                    event.key === ' '
                  ) {
                    event.preventDefault()
                    chooseStrategy('Partial delivery')
                  }
                }}
              >
                <div className="decision-option-top">
                  <span className="decision-option-number">
                    03
                  </span>

                  <span className="decision-option-icon">
                    <Package size={21} />
                  </span>
                </div>

                <h3>Partial delivery</h3>

                <p>
                  Receive completed inventory first and arrange
                  delivery of the remaining quantity separately.
                </p>

                <div className="decision-detail">
                  <span>Completed quantity</span>

                  <strong>
                    {completed.toLocaleString('en-IN')}
                  </strong>
                </div>

                <div className="decision-detail">
                  <span>Remaining quantity</span>

                  <strong>
                    {remaining.toLocaleString('en-IN')}
                  </strong>
                </div>

                <div className="decision-progress">
                  <div className="decision-progress-track">
                    <div
                      style={{
                        width: `${completionPercentage}%`,
                      }}
                    />
                  </div>

                  <span>
                    {completionPercentage.toFixed(0)}% completed
                  </span>
                </div>

                <div className="decision-detail">
                  <span>Reported status</span>

                  <strong>
                    {decision.option_3_partial_delivery.reported_status ||
                      'Not recorded'}
                  </strong>
                </div>

                <div className="decision-detail">
                  <span>Split shipment cost</span>

                  <strong>
                    {decision.option_3_partial_delivery.split_shipment_cost ||
                      'Not recorded'}
                  </strong>
                </div>

                {decision.option_3_partial_delivery.note && (
                  <p className="decision-option-note">
                    {decision.option_3_partial_delivery.note}
                  </p>
                )}

                <span className="decision-option-footer">
                  {selectedStrategy === 'Partial delivery'
                    ? '✓ SELECTED'
                    : 'SELECT TO CHOOSE'}
                </span>
              </article>

              {/* STRATEGY 4 */}

              <article
                className={`decision-option decision-option-wide ${
                  selectedStrategy === 'Alternative vendors'
                    ? 'decision-option-selected'
                    : ''
                }`}
                role="button"
                tabIndex={0}
                aria-pressed={
                  selectedStrategy === 'Alternative vendors'
                }
                onClick={() =>
                  chooseStrategy('Alternative vendors')
                }
                onKeyDown={(event) => {
                  if (
                    event.key === 'Enter' ||
                    event.key === ' '
                  ) {
                    event.preventDefault()
                    chooseStrategy('Alternative vendors')
                  }
                }}
              >
                <div className="decision-option-top">
                  <span className="decision-option-number">
                    04
                  </span>

                  <span className="decision-option-icon">
                    <Building2 size={21} />
                  </span>
                </div>

                <h3>Alternative vendors</h3>

                <p>
                  Compare supplier availability, estimated cost,
                  lead time and reliability.
                </p>

                {decision.option_4_alternatives?.length ? (
                  <div className="decision-alternatives-table">

                    <div className="decision-table-header">
                      <span>SUPPLIER</span>
                      <span>AVAILABLE</span>
                      <span>QUOTED COST</span>
                      <span>LEAD TIME</span>
                      <span>RELIABILITY</span>
                    </div>

                    {decision.option_4_alternatives.map(
                      (alternative, index) => (
                        <div
                          className="decision-table-row"
                          key={`${alternative.vendor_name}-${index}`}
                        >
                          <strong>
                            {alternative.vendor_name ||
                              'Alternative vendor'}
                          </strong>

                          <span>
                            {alternative.available_quantity?.toLocaleString(
                              'en-IN',
                            ) ?? '—'}
                          </span>

                          <span>
                            {formatCurrency(
                              alternative.quoted_cost,
                            )}
                          </span>

                          <span>
                            {alternative.estimated_lead_time_days ??
                              '—'} days
                          </span>

                          <span>
                            <span
                              className={`decision-risk-pill risk-${riskLevel(
                                alternative.reliability,
                              )}`}
                            >
                              {alternative.reliability ?? 'Unknown'}
                            </span>
                          </span>
                        </div>
                      ),
                    )}

                  </div>
                ) : (
                  <div className="decision-option-note">
                    No alternative supplier quotes available.
                  </div>
                )}

                <span className="decision-option-footer">
                  {selectedStrategy === 'Alternative vendors'
                    ? '✓ SELECTED'
                    : 'SELECT TO CHOOSE'}
                </span>
              </article>

            </div>
          </section>

          {/* BUYER DECISION WORKSPACE */}

          <section
            className="decision-record"
            id="buyer-decision-workspace"
          >

            <div className="decision-record-heading">
              <div className="decision-record-icon">
                <ShieldCheck size={25} />
              </div>

              <div>
                <span className="decision-eyebrow">
                  HUMAN-IN-THE-LOOP CONTROL
                </span>

                <h2>
                  {editingId !== null
                    ? `Edit decision #${editingId}`
                    : 'Buyer decision workspace'}
                </h2>

                <p>
                  Review the recommended action, enter the reason
                  and planned action date, and confirm the final decision.
                </p>
              </div>
            </div>

            <div className="decision-selected-strategy">
              <strong>Selected strategy:</strong>

              <span>
                {selectedStrategy ||
                  'No strategy selected — choose one above.'}
              </span>
            </div>

            <div className="decision-form-grid">

              <div className="decision-form-field decision-form-full">
                <label htmlFor="buyer-decision">
                  FINAL PROCUREMENT DECISION *
                </label>

                <textarea
                  id="buyer-decision"
                  value={form.employee_decision}
                  onChange={(event) =>
                    updateForm(
                      'employee_decision',
                      event.target.value,
                    )
                  }
                  placeholder="Select a strategy above or enter your final procurement action."
                  rows={4}
                  maxLength={200}
                />

                <small>
                  {form.employee_decision.length}/200 characters
                </small>
              </div>

              <div className="decision-form-field decision-form-full">
                <label htmlFor="decision-reason">
                  BUSINESS JUSTIFICATION / DECISION REASON
                </label>

                <textarea
                  id="decision-reason"
                  value={form.decision_reason}
                  onChange={(event) =>
                    updateForm(
                      'decision_reason',
                      event.target.value,
                    )
                  }
                  placeholder="Explain why this strategy was selected. Include delivery impact, supplier evidence, operational risks or cost considerations."
                  rows={4}
                  maxLength={5000}
                />

                <small>
                  {form.decision_reason.length}/5000 characters
                </small>
              </div>

              <div className="decision-form-field">
                <label htmlFor="planned-action-date">
                  <CalendarDays size={15} />
                  PLANNED ACTION DATE
                </label>

                <input
                  id="planned-action-date"
                  type="date"
                  value={form.planned_action_date}
                  onChange={(event) =>
                    updateForm(
                      'planned_action_date',
                      event.target.value,
                    )
                  }
                />
              </div>

              <div className="decision-form-field">
                <label htmlFor="decision-status">
                  <Activity size={15} />
                  DECISION STATUS
                </label>

                <select
                  id="decision-status"
                  value={form.decision_status}
                  onChange={(event) =>
                    updateForm(
                      'decision_status',
                      event.target.value as DecisionStatus,
                    )
                  }
                >
                  {STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {status}
                    </option>
                  ))}
                </select>
              </div>

            </div>

            <div className="decision-record-footer">

              {editingId !== null && (
                <button
                  type="button"
                  className="decision-cancel-button"
                  onClick={resetForm}
                  disabled={saving}
                >
                  <X size={17} />
                  Cancel editing
                </button>
              )}

              <button
                type="button"
                className="decision-save-button"
                onClick={saveDecision}
                disabled={
                  saving ||
                  !selectedStrategy ||
                  form.employee_decision.trim().length < 3
                }
              >
                {saving ? (
                  <RefreshCw
                    size={17}
                    className="decision-spin"
                  />
                ) : (
                  <Save size={17} />
                )}

                {saving
                  ? 'Saving decision...'
                  : editingId !== null
                    ? 'Update buyer decision'
                    : 'Confirm buyer decision'}

                {!saving && <ArrowRight size={17} />}
              </button>

            </div>

          </section>

          {/* DECISION HISTORY */}

          <section className="decision-record decision-history-section">

            <div className="decision-record-heading">
              <div className="decision-record-icon">
                <History size={25} />
              </div>

              <div>
                <span className="decision-eyebrow">
                  PROCUREMENT AUDIT TRAIL
                </span>

                <h2>Decision history</h2>

                <p>
                  Review, update and manage previously recorded
                  buyer decisions for order #{selectedOrderId}.
                </p>
              </div>

              <button
                className="decision-history-refresh"
                onClick={() => {
                  if (selectedOrderId !== null) {
                    loadHistory(selectedOrderId)
                  }
                }}
                disabled={loadingHistory}
                title="Refresh decision history"
              >
                <RefreshCw
                  size={16}
                  className={
                    loadingHistory ? 'decision-spin' : ''
                  }
                />
              </button>
            </div>

            {loadingHistory ? (
              <div className="decision-loading">
                <RefreshCw
                  size={20}
                  className="decision-spin"
                />

                Loading saved decisions...
              </div>
            ) : historyError ? (
              <div className="decision-message decision-error">
                <AlertTriangle size={18} />
                {historyError}
              </div>
            ) : history.length === 0 ? (
              <div className="decision-empty">
                <History size={30} />

                <h3>No decisions recorded yet</h3>

                <p>
                  Confirm your first buyer decision to create
                  a procurement audit record.
                </p>
              </div>
            ) : (
              <div className="decision-history-table-wrap">

                <table className="decision-history-table">

                  <thead>
                    <tr>
                      <th>REFERENCE</th>
                      <th>SELECTED STRATEGY</th>
                      <th>BUYER ACTION</th>
                      <th>PLANNED DATE</th>
                      <th>STATUS</th>
                      <th>CREATED</th>
                      <th>ACTIONS</th>
                    </tr>
                  </thead>

                  <tbody>
                    {history.map((record) => (
                      <tr key={record.decision_id}>

                        <td>
                          <strong>
                            #{record.decision_id}
                          </strong>
                        </td>

                        <td>
                          <span className="decision-strategy-cell">
                            {record.recommendation ||
                              'Not recorded'}
                          </span>
                        </td>

                        <td>
                          <span className="decision-action-cell">
                            {record.employee_decision ||
                              'Not recorded'}
                          </span>
                        </td>

                        <td>
                          {formatDate(
                            record.planned_action_date,
                          )}
                        </td>

                        <td>
                          <span
                            className={`decision-status status-${(
                              record.decision_status || 'Planned'
                            )
                              .toLowerCase()
                              .replace(/\s+/g, '-')}`}
                          >
                            {record.decision_status || 'Planned'}
                          </span>
                        </td>

                        <td>
                          {formatDateTime(record.created_at)}
                        </td>

                        <td>
                          <div className="decision-actions">

                            <button
                              type="button"
                              className="decision-action-button view"
                              title="View decision"
                              onClick={() =>
                                viewDecision(record)
                              }
                            >
                              <Eye size={16} />
                            </button>

                            <button
                              type="button"
                              className="decision-action-button edit"
                              title="Edit decision"
                              onClick={() =>
                                editDecision(record)
                              }
                            >
                              <Pencil size={16} />
                            </button>

                            <button
                              type="button"
                              className="decision-action-button delete"
                              title="Delete decision"
                              onClick={() =>
                                deleteDecision(record)
                              }
                            >
                              <Trash2 size={16} />
                            </button>

                          </div>
                        </td>

                      </tr>
                    ))}
                  </tbody>

                </table>

              </div>
            )}

          </section>

          {/* VIEW DECISION DETAILS */}

          {viewingRecord && (
            <div
              className="decision-modal-overlay"
              onClick={() => setViewingRecord(null)}
            >
              <div
                className="decision-modal"
                role="dialog"
                aria-modal="true"
                aria-labelledby="decision-view-title"
                onClick={(event) => event.stopPropagation()}
              >

                <div className="decision-modal-header">
                  <div>
                    <span className="decision-eyebrow">
                      PROCUREMENT AUDIT RECORD
                    </span>

                    <h2 id="decision-view-title">
                      Decision #{viewingRecord.decision_id}
                    </h2>
                  </div>

                  <button
                    type="button"
                    onClick={() => setViewingRecord(null)}
                    aria-label="Close decision details"
                  >
                    <X size={20} />
                  </button>
                </div>

                <div className="decision-modal-body">

                  <div className="decision-view-item">
                    <span>Selected strategy</span>

                    <strong>
                      {viewingRecord.recommendation ||
                        'Not recorded'}
                    </strong>
                  </div>

                  <div className="decision-view-item">
                    <span>Final buyer action</span>

                    <p>
                      {viewingRecord.employee_decision ||
                        'Not recorded'}
                    </p>
                  </div>

                  <div className="decision-view-item">
                    <span>Business justification</span>

                    <p>
                      {viewingRecord.decision_reason ||
                        'No reason recorded.'}
                    </p>
                  </div>

                  <div className="decision-view-grid">

                    <div className="decision-view-item">
                      <span>Planned action date</span>

                      <strong>
                        {formatDate(
                          viewingRecord.planned_action_date,
                        )}
                      </strong>
                    </div>

                    <div className="decision-view-item">
                      <span>Decision status</span>

                      <strong>
                        {viewingRecord.decision_status ||
                          'Planned'}
                      </strong>
                    </div>

                    <div className="decision-view-item">
                      <span>Created</span>

                      <strong>
                        {formatDateTime(
                          viewingRecord.created_at,
                        )}
                      </strong>
                    </div>

                    <div className="decision-view-item">
                      <span>Last updated</span>

                      <strong>
                        {formatDateTime(
                          viewingRecord.updated_at,
                        )}
                      </strong>
                    </div>

                  </div>

                  {viewingRecord.final_outcome && (
                    <div className="decision-view-item">
                      <span>Final outcome</span>

                      <p>{viewingRecord.final_outcome}</p>
                    </div>
                  )}

                </div>

                <div className="decision-modal-footer">

                  <button
                    type="button"
                    className="decision-cancel-button"
                    onClick={() => setViewingRecord(null)}
                  >
                    Close
                  </button>

                  <button
                    type="button"
                    className="decision-save-button"
                    onClick={() => editDecision(viewingRecord)}
                  >
                    <Pencil size={16} />
                    Edit this decision
                  </button>

                </div>

              </div>
            </div>
          )}

          {/* ADVISORY FOOTER */}

          <div className="decision-footer-note">
            <ShieldCheck size={17} />

            <span>
              {decision.note}{' '}
              {decision.data &&
                `Data classification: ${decision.data}.`}
              {' '}
              Recommendations are advisory. Final procurement
              authority remains with the human buyer.
            </span>
          </div>

        </>
      )}
    </div>
  )
}