import { useState } from 'react'
import type { FormEvent } from 'react'
import {
  BrainCircuit,
  Sparkles,
  TrendingUp,
  Clock,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Activity,
  Info,
} from 'lucide-react'

import {
  predictDeliveryDelay,
} from './api'

import type {
  DelayPredictionInput,
  DelayPredictionResult,
} from './api'

const initialForm: DelayPredictionInput = {
  shipping_mode: 'Standard Class',
  market: 'USCA',
  order_region: 'Western Europe',
  customer_segment: 'Consumer',
  order_type: 'DEBIT',
  department_name: 'Fan Shop',
  category_name: 'Accessories',
  order_item_quantity: 2,
  product_price: 100,
  order_item_discount_rate: 0.1,
  order_month: 12,
  order_weekday: 4,
  order_hour: 10,
}

export default function AIPredictions() {
  const [form, setForm] = useState<DelayPredictionInput>(initialForm)
  const [result, setResult] = useState<DelayPredictionResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const updateField = (
    field: keyof DelayPredictionInput,
    value: string,
  ) => {
    const numericFields: (keyof DelayPredictionInput)[] = [
      'order_item_quantity',
      'product_price',
      'order_item_discount_rate',
      'order_month',
      'order_weekday',
      'order_hour',
    ]

    setForm((previous) => ({
      ...previous,
      [field]: numericFields.includes(field)
        ? Number(value)
        : value,
    }))
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()

    setLoading(true)
    setError('')
    setResult(null)

    try {
      const prediction = await predictDeliveryDelay(form)
      setResult(prediction)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to generate prediction. Please try again.',
      )
    } finally {
      setLoading(false)
    }
  }

  const resetForm = () => {
    setForm(initialForm)
    setResult(null)
    setError('')
  }

  const isLate = result?.prediction === 'LATE'

  return (
    <div className="prediction-page">

      {/* Page Header */}
      <div className="prediction-header">
        <div>
          <div className="prediction-eyebrow">
            <Sparkles size={15} />
            MACHINE LEARNING INTELLIGENCE
          </div>

          <h1>AI Predictions</h1>

          <p>
            Predict delivery delays using your trained machine learning model.
          </p>
        </div>

        <div className="prediction-model-badge">
          <BrainCircuit size={20} />
          <div>
            <strong>Gradient Boosting</strong>
            <span>Prediction Engine</span>
          </div>
        </div>
      </div>

      {/* Information Cards */}
      <div className="prediction-info-grid">

        <div className="prediction-info-card">
          <div className="prediction-info-icon blue">
            <BrainCircuit size={21} />
          </div>
          <div>
            <span>ML Model</span>
            <strong>Gradient Boosting</strong>
          </div>
        </div>

        <div className="prediction-info-card">
          <div className="prediction-info-icon green">
            <Activity size={21} />
          </div>
          <div>
            <span>Prediction Type</span>
            <strong>Delivery Delay</strong>
          </div>
        </div>

        <div className="prediction-info-card">
          <div className="prediction-info-icon purple">
            <TrendingUp size={21} />
          </div>
          <div>
            <span>Classification Threshold</span>
            <strong>50%</strong>
          </div>
        </div>

      </div>

      <div className="prediction-layout">

        {/* Prediction Form */}
        <section className="prediction-form-card">

          <div className="prediction-section-heading">
            <div>
              <h2>Prediction Parameters</h2>
              <p>Enter order and shipping information.</p>
            </div>

            <button
              type="button"
              className="prediction-reset-button"
              onClick={resetForm}
            >
              <RefreshCw size={15} />
              Reset
            </button>
          </div>

          <form onSubmit={handleSubmit}>

            <h3 className="prediction-group-title">
              Shipping Information
            </h3>

            <div className="prediction-fields-grid">

              <label className="prediction-field">
                <span>Shipping Mode</span>
                <input
                  value={form.shipping_mode}
                  onChange={(e) =>
                    updateField('shipping_mode', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Market</span>
                <input
                  value={form.market}
                  onChange={(e) =>
                    updateField('market', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Order Region</span>
                <input
                  value={form.order_region}
                  onChange={(e) =>
                    updateField('order_region', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Customer Segment</span>
                <input
                  value={form.customer_segment}
                  onChange={(e) =>
                    updateField('customer_segment', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Order Type</span>
                <input
                  value={form.order_type}
                  onChange={(e) =>
                    updateField('order_type', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Department Name</span>
                <input
                  value={form.department_name}
                  onChange={(e) =>
                    updateField('department_name', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field full-width">
                <span>Category Name</span>
                <input
                  value={form.category_name}
                  onChange={(e) =>
                    updateField('category_name', e.target.value)
                  }
                  required
                />
              </label>

            </div>

            <h3 className="prediction-group-title">
              Order Details
            </h3>

            <div className="prediction-fields-grid">

              <label className="prediction-field">
                <span>Item Quantity</span>
                <input
                  type="number"
                  min="1"
                  value={form.order_item_quantity}
                  onChange={(e) =>
                    updateField('order_item_quantity', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Product Price</span>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.product_price}
                  onChange={(e) =>
                    updateField('product_price', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Discount Rate (0–1)</span>
                <input
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={form.order_item_discount_rate}
                  onChange={(e) =>
                    updateField('order_item_discount_rate', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Order Month (1–12)</span>
                <input
                  type="number"
                  min="1"
                  max="12"
                  value={form.order_month}
                  onChange={(e) =>
                    updateField('order_month', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Weekday (0–6)</span>
                <input
                  type="number"
                  min="0"
                  max="6"
                  value={form.order_weekday}
                  onChange={(e) =>
                    updateField('order_weekday', e.target.value)
                  }
                  required
                />
              </label>

              <label className="prediction-field">
                <span>Order Hour (0–23)</span>
                <input
                  type="number"
                  min="0"
                  max="23"
                  value={form.order_hour}
                  onChange={(e) =>
                    updateField('order_hour', e.target.value)
                  }
                  required
                />
              </label>

            </div>

            <button
              type="submit"
              className="prediction-submit-button"
              disabled={loading}
            >
              {loading ? (
                <>
                  <Loader2 size={19} className="prediction-spinner" />
                  Generating Prediction...
                </>
              ) : (
                <>
                  <Sparkles size={19} />
                  Predict Delivery Delay
                </>
              )}
            </button>

          </form>

          {error && (
            <div className="prediction-error">
              <AlertTriangle size={19} />
              <div>
                <strong>Prediction Failed</strong>
                <p>{error}</p>
              </div>
            </div>
          )}

        </section>

        {/* Prediction Results */}
        <section className="prediction-results-card">

          <div className="prediction-section-heading">
            <div>
              <h2>Prediction Results</h2>
              <p>Machine learning analysis.</p>
            </div>
          </div>

          {!result && !loading && (
            <div className="prediction-empty-state">
              <div className="prediction-empty-icon">
                <BrainCircuit size={38} />
              </div>

              <h3>Ready to Analyze</h3>

              <p>
                Enter the order information and click Predict Delivery Delay
                to generate your prediction.
              </p>

              <div className="prediction-empty-footer">
                <Clock size={16} />
                Waiting for prediction input
              </div>
            </div>
          )}

          {loading && (
            <div className="prediction-empty-state">
              <Loader2
                size={42}
                className="prediction-spinner prediction-loading-icon"
              />
              <h3>Analyzing Order</h3>
              <p>
                Your machine learning model is calculating the delivery
                delay probability.
              </p>
            </div>
          )}

          {result && (
            <div className="prediction-result-content">

              <div
                className={`prediction-verdict ${
                  isLate ? 'late' : 'ontime'
                }`}
              >
                {isLate ? (
                  <AlertTriangle size={26} />
                ) : (
                  <CheckCircle2 size={26} />
                )}

                <div>
                  <span>MODEL PREDICTION</span>
                  <h3>{result.prediction}</h3>
                </div>
              </div>

              <div className="prediction-probability-card">
                <span>Late Delivery Probability</span>

                <strong className="late-probability">
                  {result.late_probability.toFixed(2)}%
                </strong>

                <div className="prediction-progress-track">
                  <div
                    className="prediction-progress-fill late-fill"
                    style={{
                      width: `${Math.min(
                        100,
                        Math.max(0, result.late_probability),
                      )}%`,
                    }}
                  />
                </div>
              </div>

              <div className="prediction-probability-card">
                <span>On-Time Delivery Probability</span>

                <strong className="ontime-probability">
                  {result.on_time_probability.toFixed(2)}%
                </strong>

                <div className="prediction-progress-track">
                  <div
                    className="prediction-progress-fill ontime-fill"
                    style={{
                      width: `${Math.min(
                        100,
                        Math.max(0, result.on_time_probability),
                      )}%`,
                    }}
                  />
                </div>
              </div>

              <div className="prediction-model-details">
                <h3>Model Information</h3>

                <div>
                  <span>Algorithm</span>
                  <strong>{result.model}</strong>
                </div>

                <div>
                  <span>Threshold</span>
                  <strong>
                    {(result.threshold * 100).toFixed(0)}%
                  </strong>
                </div>

                <div>
                  <span>Training Period</span>
                  <strong>{result.trained_on}</strong>
                </div>

                <div>
                  <span>Data Classification</span>
                  <strong>{result.data}</strong>
                </div>
              </div>

              <div className="prediction-disclaimer">
                <Info size={19} />
                <p>{result.disclaimer}</p>
              </div>

            </div>
          )}

        </section>

      </div>

    </div>
  )
}