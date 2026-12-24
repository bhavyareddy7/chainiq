const API_BASE = 'https://chainiq-r7j9.onrender.com'

// --------------------------------------------------
// VENDOR TYPES
// --------------------------------------------------

export interface Vendor {
  vendor_id: number
  vendor_name: string
  location: string
  category: string
  active_status: number
  order_count: number
  on_time_rate: number | null
  average_delay: number | null
  risk_band: string | null
  history_confidence: string | null
}

// --------------------------------------------------
// PURCHASE ORDER TYPES
// --------------------------------------------------

export interface PurchaseOrder {
  order_id: number
  vendor_id: number
  vendor_name: string
  order_date: string
  quantity: number
  original_promised_date: string
  latest_eta: string | null
  actual_delivery_date: string | null
  status: string
}

// --------------------------------------------------
// DELIVERY ANALYTICS TYPES
// --------------------------------------------------

export interface DeliveryAnalytics {
  delivered_orders: number
  late_orders: number
  on_time_rate: number
  average_delay_days: number
  open_orders: number
  overdue_orders: number
  as_of: string
  data: string
}

// --------------------------------------------------
// SHIPMENT TYPES
// --------------------------------------------------

export interface ShipmentEvent {
  event_name: string
  event_timestamp: string
  event_source: string
}

export interface Shipment {
  shipment_id: number
  order_id: number
  latest_eta: string | null
  current_status: string
  dispatch_date: string | null
}

export interface ShipmentDetails {
  shipment: Shipment | null
  events: ShipmentEvent[]
  data: string
}

// --------------------------------------------------
// MACHINE LEARNING PREDICTION TYPES
// --------------------------------------------------

export interface DelayPredictionInput {
  shipping_mode: string
  market: string
  order_region: string
  customer_segment: string
  order_type: string
  department_name: string
  category_name: string

  order_item_quantity: number
  product_price: number
  order_item_discount_rate: number

  order_month: number
  order_weekday: number
  order_hour: number
}

export interface DelayPredictionResult {
  late_probability: number
  on_time_probability: number
  prediction: 'LATE' | 'NOT LATE'
  threshold: number
  model: string
  trained_on: string
  data: string
  disclaimer: string
}

// --------------------------------------------------
// COMMON GET REQUEST
// --------------------------------------------------

async function apiGet<T>(endpoint: string): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`)

  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }

  return response.json()
}

// --------------------------------------------------
// COMMON POST REQUEST
// --------------------------------------------------

async function apiPost<T>(
  endpoint: string,
  body: unknown,
): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(body),
  })

  if (!response.ok) {
    let message = `API error: ${response.status}`

    try {
      const error = await response.json()

      if (typeof error.detail === 'string') {
        message = error.detail
      } else if (error.detail) {
        message = JSON.stringify(error.detail)
      }
    } catch {
      // Keep the default error message.
    }

    throw new Error(message)
  }

  return response.json()
}

// --------------------------------------------------
// HEALTH API
// --------------------------------------------------

export const getHealth = () =>
  apiGet<{
    status: string
    data: string
    as_of: string
  }>('/health')

// --------------------------------------------------
// VENDOR API
// --------------------------------------------------

export const getVendors = () =>
  apiGet<Vendor[]>('/vendors')

// --------------------------------------------------
// PURCHASE ORDER API
// --------------------------------------------------

export const getOrders = (limit = 500) =>
  apiGet<PurchaseOrder[]>(`/orders?limit=${limit}`)

// --------------------------------------------------
// DELIVERY ANALYTICS API
// --------------------------------------------------

export const getDeliveryAnalytics = () =>
  apiGet<DeliveryAnalytics>('/analytics/delivery')

// --------------------------------------------------
// SHIPMENT DETAILS API
// --------------------------------------------------

export const getShipmentDetails = (orderId: number) =>
  apiGet<ShipmentDetails>(`/orders/${orderId}/shipment`)

// --------------------------------------------------
// ADD SHIPMENT EVENT API
// --------------------------------------------------

export async function addShipmentEvent(
  shipmentId: number,
  event: {
    event_name: string
    event_timestamp: string
    event_source: string
    notes?: string
  },
) {
  return apiPost<{
    event_id: number
    saved: boolean
    new_status: string
  }>(`/shipments/${shipmentId}/events`, event)
}

// --------------------------------------------------
// AI DELIVERY DELAY PREDICTION API
// --------------------------------------------------

export const predictDeliveryDelay = (
  input: DelayPredictionInput,
) =>
  apiPost<DelayPredictionResult>(
    '/predictions/delay',
    input,
  )

// --------------------------------------------------
// VENDOR TYPES
// --------------------------------------------------

export interface Vendor {
  vendor_id: number
  vendor_name: string
  location: string
  category: string
  active_status: number
  order_count: number
  on_time_rate: number | null
  average_delay: number | null
  risk_band: string | null
  history_confidence: string | null
}

// --------------------------------------------------
// PURCHASE ORDER TYPES
// --------------------------------------------------

export interface PurchaseOrder {
  order_id: number
  vendor_id: number
  vendor_name: string
  order_date: string
  quantity: number
  original_promised_date: string
  latest_eta: string | null
  actual_delivery_date: string | null
  status: string
}

// --------------------------------------------------
// DELIVERY ANALYTICS TYPES
// --------------------------------------------------

export interface DeliveryAnalytics {
  delivered_orders: number
  late_orders: number
  on_time_rate: number
  average_delay_days: number
  open_orders: number
  overdue_orders: number
  as_of: string
  data: string
}

// --------------------------------------------------
// SHIPMENT TYPES
// --------------------------------------------------

export interface ShipmentEvent {
  event_name: string
  event_timestamp: string
  event_source: string
}

export interface Shipment {
  shipment_id: number
  order_id: number
  latest_eta: string | null
  current_status: string
  dispatch_date: string | null
}

export interface ShipmentDetails {
  shipment: Shipment | null
  events: ShipmentEvent[]
  data: string
}

// --------------------------------------------------
// MACHINE LEARNING PREDICTION TYPES
// --------------------------------------------------

export interface DelayPredictionInput {
  shipping_mode: string
  market: string
  order_region: string
  customer_segment: string
  order_type: string
  department_name: string
  category_name: string

  order_item_quantity: number
  product_price: number
  order_item_discount_rate: number

  order_month: number
  order_weekday: number
  order_hour: number
}

export interface DelayPredictionResult {
  late_probability: number
  on_time_probability: number
  prediction: 'LATE' | 'NOT LATE'
  threshold: number
  model: string
  trained_on: string
  data: string
  disclaimer: string
}

// --------------------------------------------------
// COMMON GET REQUEST
// --------------------------------------------------

async function apiGet<T>(endpoint: string): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`)

  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }

  return response.json()
}

// --------------------------------------------------
// COMMON POST REQUEST
// --------------------------------------------------

async function apiPost<T>(
  endpoint: string,
  body: unknown,
): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(body),
  })

  if (!response.ok) {
    let message = `API error: ${response.status}`

    try {
      const error = await response.json()

      if (typeof error.detail === 'string') {
        message = error.detail
      } else if (error.detail) {
        message = JSON.stringify(error.detail)
      }
    } catch {
      // Keep the default error message.
    }

    throw new Error(message)
  }

  return response.json()
}

// --------------------------------------------------
// HEALTH API
// --------------------------------------------------

export const getHealth = () =>
  apiGet<{
    status: string
    data: string
    as_of: string
  }>('/health')

// --------------------------------------------------
// VENDOR API
// --------------------------------------------------

export const getVendors = () =>
  apiGet<Vendor[]>('/vendors')

// --------------------------------------------------
// PURCHASE ORDER API
// --------------------------------------------------

export const getOrders = (limit = 500) =>
  apiGet<PurchaseOrder[]>(`/orders?limit=${limit}`)

// --------------------------------------------------
// DELIVERY ANALYTICS API
// --------------------------------------------------

export const getDeliveryAnalytics = () =>
  apiGet<DeliveryAnalytics>('/analytics/delivery')

// --------------------------------------------------
// SHIPMENT DETAILS API
// --------------------------------------------------

export const getShipmentDetails = (orderId: number) =>
  apiGet<ShipmentDetails>(`/orders/${orderId}/shipment`)

// --------------------------------------------------
// ADD SHIPMENT EVENT API
// --------------------------------------------------

export async function addShipmentEvent(
  shipmentId: number,
  event: {
    event_name: string
    event_timestamp: string
    event_source: string
    notes?: string
  },
) {
  return apiPost<{
    event_id: number
    saved: boolean
    new_status: string
  }>(`/shipments/${shipmentId}/events`, event)
}

// --------------------------------------------------
// AI DELIVERY DELAY PREDICTION API
// --------------------------------------------------

export const predictDeliveryDelay = (
  input: DelayPredictionInput,
) =>
  apiPost<DelayPredictionResult>(
    '/predictions/delay',
    input,
  )
