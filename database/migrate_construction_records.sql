-- ============================================================
-- InfraOps AI — Construction Records & Supply Chain Migration
-- Tables: suppliers, equipment, fuel_records, purchase_orders,
--         purchase_order_items, goods_receipts, goods_receipt_items,
--         supplier_invoices, supplier_payments, maintenance_records
-- ============================================================

-- 1. Suppliers Table
CREATE TABLE IF NOT EXISTS suppliers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    supplier_code VARCHAR(30) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    contact_person VARCHAR(100),
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(120),
    address TEXT,
    category VARCHAR(80) NOT NULL,
    tax_number VARCHAR(50),
    payment_terms VARCHAR(80) DEFAULT 'Net 30',
    bank_details TEXT,
    status ENUM('Active', 'Inactive') DEFAULT 'Active',
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_supplier_name (name),
    INDEX idx_supplier_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. Equipment & Vehicles Table
CREATE TABLE IF NOT EXISTS equipment (
    id INT AUTO_INCREMENT PRIMARY KEY,
    equipment_code VARCHAR(30) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    type VARCHAR(80) NOT NULL,
    serial_number VARCHAR(80),
    registration_no VARCHAR(50),
    make_model VARCHAR(100),
    project_id INT NULL,
    operator_id INT NULL,
    purchase_date DATE NULL,
    purchase_cost DECIMAL(14,2) NULL,
    current_meter_reading DECIMAL(10,2) DEFAULT 0.00,
    meter_unit ENUM('Hours', 'Km') DEFAULT 'Hours',
    fuel_type ENUM('Diesel', 'Petrol', 'CNG', 'Electric', 'Other') DEFAULT 'Diesel',
    maintenance_due_date DATE NULL,
    status ENUM('Available', 'Assigned', 'Under Maintenance', 'Retired') DEFAULT 'Available',
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
    FOREIGN KEY (operator_id) REFERENCES personnel(id) ON DELETE SET NULL,
    INDEX idx_equipment_type (type),
    INDEX idx_equipment_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. Diesel & Fuel Transactions
CREATE TABLE IF NOT EXISTS fuel_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    fuel_code VARCHAR(30) NOT NULL UNIQUE,
    transaction_type ENUM('Purchase', 'Issue') NOT NULL,
    transaction_date DATETIME NOT NULL,
    project_id INT NOT NULL,
    equipment_id INT NULL,
    supplier_id INT NULL,
    fuel_type ENUM('Diesel', 'Petrol', 'Lubricant') DEFAULT 'Diesel',
    quantity_litres DECIMAL(10,2) NOT NULL,
    rate_per_litre DECIMAL(10,2) NOT NULL,
    total_cost DECIMAL(14,2) NOT NULL,
    invoice_receipt_no VARCHAR(80),
    storage_location VARCHAR(120),
    meter_reading DECIMAL(10,2) NULL,
    issued_to_id INT NULL,
    recorded_by INT NOT NULL,
    expense_id INT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT,
    FOREIGN KEY (equipment_id) REFERENCES equipment(id) ON DELETE SET NULL,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE SET NULL,
    FOREIGN KEY (issued_to_id) REFERENCES personnel(id) ON DELETE SET NULL,
    FOREIGN KEY (recorded_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (expense_id) REFERENCES expenses(id) ON DELETE SET NULL,
    INDEX idx_fuel_date (transaction_date),
    INDEX idx_fuel_type (transaction_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. Purchase Orders Table
CREATE TABLE IF NOT EXISTS purchase_orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    po_number VARCHAR(35) NOT NULL UNIQUE,
    supplier_id INT NOT NULL,
    project_id INT NOT NULL,
    order_date DATE NOT NULL,
    expected_delivery_date DATE NULL,
    subtotal DECIMAL(14,2) DEFAULT 0.00,
    tax_amount DECIMAL(12,2) DEFAULT 0.00,
    discount_amount DECIMAL(12,2) DEFAULT 0.00,
    total_amount DECIMAL(14,2) NOT NULL,
    status ENUM('Draft', 'Approved', 'Partially Received', 'Received', 'Cancelled') DEFAULT 'Draft',
    payment_terms VARCHAR(80),
    notes TEXT,
    created_by INT NOT NULL,
    approved_by INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_po_status (status),
    INDEX idx_po_order_date (order_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 5. Purchase Order Items Table
CREATE TABLE IF NOT EXISTS purchase_order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    po_id INT NOT NULL,
    material_id INT NULL,
    item_description VARCHAR(200) NOT NULL,
    quantity DECIMAL(12,2) NOT NULL,
    unit VARCHAR(30) NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    total_price DECIMAL(14,2) NOT NULL,
    received_quantity DECIMAL(12,2) DEFAULT 0.00,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (po_id) REFERENCES purchase_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (material_id) REFERENCES materials(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 6. Goods Receipts / Deliveries (GRN)
CREATE TABLE IF NOT EXISTS goods_receipts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    grn_number VARCHAR(35) NOT NULL UNIQUE,
    po_id INT NULL,
    supplier_id INT NOT NULL,
    project_id INT NOT NULL,
    delivery_date DATE NOT NULL,
    delivery_note_number VARCHAR(80),
    received_by INT NOT NULL,
    status ENUM('Draft', 'Verified', 'Rejected') DEFAULT 'Verified',
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (po_id) REFERENCES purchase_orders(id) ON DELETE SET NULL,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT,
    FOREIGN KEY (received_by) REFERENCES users(id) ON DELETE RESTRICT,
    INDEX idx_grn_date (delivery_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 7. Goods Receipt Items
CREATE TABLE IF NOT EXISTS goods_receipt_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    grn_id INT NOT NULL,
    po_item_id INT NULL,
    material_id INT NULL,
    item_description VARCHAR(200) NOT NULL,
    received_quantity DECIMAL(12,2) NOT NULL,
    accepted_quantity DECIMAL(12,2) NOT NULL,
    rejected_quantity DECIMAL(12,2) DEFAULT 0.00,
    unit VARCHAR(30) NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    remarks TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (grn_id) REFERENCES goods_receipts(id) ON DELETE CASCADE,
    FOREIGN KEY (po_item_id) REFERENCES purchase_order_items(id) ON DELETE SET NULL,
    FOREIGN KEY (material_id) REFERENCES materials(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 8. Supplier Invoices Table
CREATE TABLE IF NOT EXISTS supplier_invoices (
    id INT AUTO_INCREMENT PRIMARY KEY,
    invoice_code VARCHAR(35) NOT NULL UNIQUE,
    supplier_invoice_no VARCHAR(80) NOT NULL,
    supplier_id INT NOT NULL,
    po_id INT NULL,
    grn_id INT NULL,
    project_id INT NOT NULL,
    invoice_date DATE NOT NULL,
    due_date DATE NULL,
    total_amount DECIMAL(14,2) NOT NULL,
    paid_amount DECIMAL(14,2) DEFAULT 0.00,
    status ENUM('Pending', 'Partially Paid', 'Paid', 'Cancelled') DEFAULT 'Pending',
    expense_id INT NULL,
    notes TEXT,
    recorded_by INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE RESTRICT,
    FOREIGN KEY (po_id) REFERENCES purchase_orders(id) ON DELETE SET NULL,
    FOREIGN KEY (grn_id) REFERENCES goods_receipts(id) ON DELETE SET NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT,
    FOREIGN KEY (recorded_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (expense_id) REFERENCES expenses(id) ON DELETE SET NULL,
    INDEX idx_inv_status (status),
    INDEX idx_inv_date (invoice_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 9. Supplier Payments Table
CREATE TABLE IF NOT EXISTS supplier_payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    payment_number VARCHAR(35) NOT NULL UNIQUE,
    invoice_id INT NOT NULL,
    supplier_id INT NOT NULL,
    project_id INT NOT NULL,
    payment_date DATE NOT NULL,
    amount DECIMAL(14,2) NOT NULL,
    payment_method ENUM('Bank Transfer', 'Cheque', 'Cash', 'Pay Order', 'Online') DEFAULT 'Bank Transfer',
    reference_no VARCHAR(80),
    recorded_by INT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (invoice_id) REFERENCES supplier_invoices(id) ON DELETE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT,
    FOREIGN KEY (recorded_by) REFERENCES users(id) ON DELETE RESTRICT,
    INDEX idx_pay_date (payment_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 10. Maintenance Records Table
CREATE TABLE IF NOT EXISTS maintenance_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    maintenance_code VARCHAR(30) NOT NULL UNIQUE,
    equipment_id INT NOT NULL,
    project_id INT NULL,
    service_date DATE NOT NULL,
    maintenance_type ENUM('Routine Service', 'Preventive', 'Breakdown Repair', 'Overhaul', 'Tire / Track Service', 'Inspection') DEFAULT 'Routine Service',
    description TEXT NOT NULL,
    service_provider_id INT NULL,
    parts_cost DECIMAL(12,2) DEFAULT 0.00,
    labor_cost DECIMAL(12,2) DEFAULT 0.00,
    total_cost DECIMAL(12,2) NOT NULL,
    meter_reading_at_service DECIMAL(10,2) NULL,
    next_service_date DATE NULL,
    next_service_meter DECIMAL(10,2) NULL,
    status ENUM('Completed', 'In Progress', 'Scheduled', 'Cancelled') DEFAULT 'Completed',
    recorded_by INT NOT NULL,
    expense_id INT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (equipment_id) REFERENCES equipment(id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
    FOREIGN KEY (service_provider_id) REFERENCES suppliers(id) ON DELETE SET NULL,
    FOREIGN KEY (recorded_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (expense_id) REFERENCES expenses(id) ON DELETE SET NULL,
    INDEX idx_mnt_date (service_date),
    INDEX idx_mnt_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
