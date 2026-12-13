USE supply_chain_ai;

CREATE TABLE IF NOT EXISTS vendors (
    vendor_id     INT AUTO_INCREMENT PRIMARY KEY,
    vendor_name   VARCHAR(100) NOT NULL,
    location      VARCHAR(100),
    category      VARCHAR(60),
    active_status TINYINT(1) NOT NULL DEFAULT 1,
    is_synthetic  TINYINT(1) NOT NULL DEFAULT 1
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS purchase_orders (
    order_id               INT AUTO_INCREMENT PRIMARY KEY,
    vendor_id              INT NOT NULL,
    order_date             DATE NOT NULL,
    quantity               INT NOT NULL,
    unit_cost              DECIMAL(12,2) NOT NULL,
    original_promised_date DATE NOT NULL,
    is_synthetic           TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_po_vendor FOREIGN KEY (vendor_id) REFERENCES vendors(vendor_id),
    CONSTRAINT chk_po_qty CHECK (quantity > 0),
    CONSTRAINT chk_po_dates CHECK (original_promised_date >= order_date)
) ENGINE=InnoDB;