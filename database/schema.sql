CREATE TABLE IF NOT EXISTS production_updates (
    update_id          INT AUTO_INCREMENT PRIMARY KEY,
    order_id           INT NOT NULL,
    update_date        DATE NOT NULL,
    quantity_completed INT NOT NULL,
    reported_status    VARCHAR(60),
    delay_reason       VARCHAR(200),
    source             VARCHAR(40) NOT NULL,
    is_synthetic       TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_pu_order FOREIGN KEY (order_id) REFERENCES purchase_orders(order_id),
    CONSTRAINT chk_pu_qty CHECK (quantity_completed >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS shipments (
    shipment_id    INT AUTO_INCREMENT PRIMARY KEY,
    order_id       INT NOT NULL,
    dispatch_date  DATE,
    current_status VARCHAR(40) NOT NULL,
    latest_eta     DATE,
    is_synthetic   TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_ship_order FOREIGN KEY (order_id) REFERENCES purchase_orders(order_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS tracking_events (
    event_id        INT AUTO_INCREMENT PRIMARY KEY,
    shipment_id     INT NOT NULL,
    event_name      VARCHAR(40) NOT NULL,
    event_timestamp DATETIME NOT NULL,
    event_source    VARCHAR(40) NOT NULL,
    notes           VARCHAR(200),
    is_synthetic    TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_te_shipment FOREIGN KEY (shipment_id) REFERENCES shipments(shipment_id)
) ENGINE=InnoDB;