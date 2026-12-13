CREATE TABLE IF NOT EXISTS delivery_records (
    delivery_id          INT AUTO_INCREMENT PRIMARY KEY,
    order_id             INT NOT NULL,
    actual_delivery_date DATE NOT NULL,
    delivered_quantity   INT NOT NULL,
    outcome              VARCHAR(30) NOT NULL,
    is_synthetic         TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_dr_order FOREIGN KEY (order_id) REFERENCES purchase_orders(order_id),
    CONSTRAINT chk_dr_qty CHECK (delivered_quantity >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS vendor_performance (
    performance_id        INT AUTO_INCREMENT PRIMARY KEY,
    vendor_id             INT NOT NULL,
    period                VARCHAR(20) NOT NULL,
    order_count           INT NOT NULL,
    on_time_rate          DECIMAL(5,2),
    average_delay         DECIMAL(6,2),
    quality_metric        DECIMAL(5,2) NULL,
    is_synthetic          TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_vp_vendor FOREIGN KEY (vendor_id) REFERENCES vendors(vendor_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS alternative_quotes (
    quote_id              INT AUTO_INCREMENT PRIMARY KEY,
    order_id              INT NOT NULL,
    alternative_vendor_id INT NOT NULL,
    available_quantity    INT NOT NULL,
    quoted_cost           DECIMAL(12,2) NOT NULL,
    estimated_lead_time   INT NOT NULL,
    is_synthetic          TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_aq_order FOREIGN KEY (order_id) REFERENCES purchase_orders(order_id),
    CONSTRAINT fk_aq_vendor FOREIGN KEY (alternative_vendor_id) REFERENCES vendors(vendor_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS decision_records (
    decision_id       INT AUTO_INCREMENT PRIMARY KEY,
    order_id          INT NOT NULL,
    options_compared  TEXT,
    recommendation    VARCHAR(200),
    employee_decision VARCHAR(200),
    final_outcome     VARCHAR(200),
    created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_synthetic      TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_dec_order FOREIGN KEY (order_id) REFERENCES purchase_orders(order_id)
) ENGINE=InnoDB;