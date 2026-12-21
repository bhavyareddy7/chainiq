from sqlalchemy import text

from src.database.db import get_engine


def query_data(sql, params=None):
    with get_engine().connect() as conn:
        result = conn.execute(text(sql), params or {})
        return [
            dict(row._mapping)
            for row in result
        ]


def generate_overview_dashboard():
    """Build an overview dashboard using MySQL data."""

    delivery = query_data("""
        SELECT
            COUNT(*) AS delivered_orders,
            COALESCE(
                SUM(
                    d.actual_delivery_date >
                    p.original_promised_date
                ), 0
            ) AS late_orders,
            ROUND(
                100 * AVG(
                    d.actual_delivery_date <=
                    p.original_promised_date
                ), 2
            ) AS on_time_rate,
            ROUND(
                AVG(
                    GREATEST(
                        DATEDIFF(
                            d.actual_delivery_date,
                            p.original_promised_date
                        ), 0
                    )
                ), 2
            ) AS average_delay_days
        FROM purchase_orders p
        JOIN delivery_records d
            ON d.order_id = p.order_id
    """)[0]

    open_orders = query_data("""
        SELECT
            COUNT(*) AS open_orders,
            COALESCE(
                SUM(
                    p.original_promised_date < CURDATE()
                ), 0
            ) AS overdue_orders
        FROM purchase_orders p
        LEFT JOIN delivery_records d
            ON d.order_id = p.order_id
        WHERE d.delivery_id IS NULL
    """)[0]

    vendors = query_data("""
        SELECT
            v.vendor_id,
            v.vendor_name,
            v.category,
            vp.order_count,
            vp.on_time_rate,
            vp.average_delay
        FROM vendors v
        LEFT JOIN vendor_performance vp
            ON vp.vendor_id = v.vendor_id
            AND vp.period = '2025-2026'
        ORDER BY
            vp.on_time_rate ASC,
            vp.average_delay DESC
        LIMIT 20
    """)

    delayed_orders = query_data("""
        SELECT
            p.order_id,
            v.vendor_name,
            p.quantity,
            p.original_promised_date,
            s.latest_eta,
            s.current_status
        FROM purchase_orders p
        JOIN vendors v
            ON v.vendor_id = p.vendor_id
        LEFT JOIN shipments s
            ON s.order_id = p.order_id
        LEFT JOIN delivery_records d
            ON d.order_id = p.order_id
        WHERE d.delivery_id IS NULL
          AND p.original_promised_date < CURDATE()
        ORDER BY p.original_promised_date
        LIMIT 50
    """)

    return {
        "dashboard_type": "supply_chain_overview",
        "title": "Supply Chain Overview",
        "kpis": {
            **delivery,
            **open_orders,
        },
        "vendor_performance": vendors,
        "delayed_orders": delayed_orders,
        "data_source": "MySQL supply-chain database",
    }


def generate_vendor_dashboard():
    """Return vendor risk and reliability information."""

    vendors = query_data("""
        SELECT
            v.vendor_id,
            v.vendor_name,
            v.location,
            v.category,
            v.active_status,
            vp.order_count,
            vp.on_time_rate,
            vp.average_delay
        FROM vendors v
        LEFT JOIN vendor_performance vp
            ON vp.vendor_id = v.vendor_id
            AND vp.period = '2025-2026'
        ORDER BY
            vp.on_time_rate ASC,
            vp.average_delay DESC
    """)

    return {
        "dashboard_type": "vendor_performance",
        "title": "Vendor Performance Dashboard",
        "vendors": vendors,
        "data_source": "MySQL supply-chain database",
    }


def generate_delivery_dashboard():
    """Return delivery performance and delay analysis."""

    monthly = query_data("""
        SELECT
            DATE_FORMAT(
                d.actual_delivery_date,
                '%Y-%m'
            ) AS delivery_month,
            COUNT(*) AS delivered_orders,
            SUM(
                d.actual_delivery_date >
                p.original_promised_date
            ) AS late_orders,
            ROUND(
                100 * AVG(
                    d.actual_delivery_date <=
                    p.original_promised_date
                ), 2
            ) AS on_time_rate
        FROM purchase_orders p
        JOIN delivery_records d
            ON d.order_id = p.order_id
        GROUP BY delivery_month
        ORDER BY delivery_month
    """)

    return {
        "dashboard_type": "delivery_performance",
        "title": "Delivery Performance Dashboard",
        "monthly_performance": monthly,
        "data_source": "MySQL supply-chain database",
    }


def generate_shipment_dashboard():
    """Return current shipment status information."""

    shipments = query_data("""
        SELECT
            s.shipment_id,
            s.order_id,
            v.vendor_name,
            s.latest_eta,
            s.current_status,
            s.dispatch_date
        FROM shipments s
        JOIN purchase_orders p
            ON p.order_id = s.order_id
        JOIN vendors v
            ON v.vendor_id = p.vendor_id
        ORDER BY s.latest_eta
    """)

    status_summary = query_data("""
        SELECT
            current_status,
            COUNT(*) AS shipment_count
        FROM shipments
        GROUP BY current_status
        ORDER BY shipment_count DESC
    """)

    return {
        "dashboard_type": "shipment_tracking",
        "title": "Shipment Tracking Dashboard",
        "shipments": shipments,
        "status_summary": status_summary,
        "data_source": "MySQL supply-chain database",
    }


def generate_dashboard(request: str):
    """
    Identify the requested dashboard category and return
    actual database-backed dashboard data.
    """

    request = request.lower().strip()

    if any(word in request for word in (
        "vendor",
        "supplier",
        "risk",
        "reliability",
    )):
        return generate_vendor_dashboard()

    if any(word in request for word in (
        "delivery",
        "late order",
        "delay",
        "on time",
    )):
        return generate_delivery_dashboard()

    if any(word in request for word in (
        "shipment",
        "tracking",
        "dispatch",
        "transport",
    )):
        return generate_shipment_dashboard()

    return generate_overview_dashboard()