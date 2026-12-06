-- =================================================================
-- RBAC Migration: Role-Based Access Control for InfraOps AI
-- Safe migration — does not modify existing tables destructively
-- =================================================================

-- 1. System Modules table
CREATE TABLE IF NOT EXISTS system_modules (
    id INT AUTO_INCREMENT PRIMARY KEY,
    module_key VARCHAR(50) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    icon_class VARCHAR(60) DEFAULT 'fa-solid fa-cube',
    sort_order INT DEFAULT 0,
    description VARCHAR(255) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. Role permissions table (default permissions per role)
CREATE TABLE IF NOT EXISTS role_permissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role ENUM('Admin','Project Manager','Site Supervisor','Data Entry Staff') NOT NULL,
    module_id INT NOT NULL,
    can_view TINYINT(1) NOT NULL DEFAULT 0,
    can_create TINYINT(1) NOT NULL DEFAULT 0,
    can_edit TINYINT(1) NOT NULL DEFAULT 0,
    can_delete TINYINT(1) NOT NULL DEFAULT 0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_role_module (role, module_id),
    FOREIGN KEY (module_id) REFERENCES system_modules(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. Individual user permission overrides
CREATE TABLE IF NOT EXISTS user_permission_overrides (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    module_id INT NOT NULL,
    can_view TINYINT(1) DEFAULT NULL,
    can_create TINYINT(1) DEFAULT NULL,
    can_edit TINYINT(1) DEFAULT NULL,
    can_delete TINYINT(1) DEFAULT NULL,
    granted_by INT DEFAULT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_user_module (user_id, module_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (module_id) REFERENCES system_modules(id) ON DELETE CASCADE,
    FOREIGN KEY (granted_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. Seed the system modules
INSERT IGNORE INTO system_modules (module_key, display_name, icon_class, sort_order, description) VALUES
('dashboard',        'Executive Dashboard',        'fa-solid fa-chart-pie',              1,  'Main analytics and overview dashboard'),
('projects',         'Construction Projects',       'fa-solid fa-road-bridge',            2,  'Road and dam project management'),
('tasks',            'Tasks & Schedule',            'fa-solid fa-list-check',             3,  'Task tracking, WBS phases, and scheduling'),
('expenses',         'Budget & Expenses',           'fa-solid fa-file-invoice-dollar',    4,  'Financial records, expense tracking'),
('inventory',        'Material Inventory',          'fa-solid fa-boxes-stacked',          5,  'Construction materials and stock management'),
('suppliers',        'Suppliers & Vendors',         'fa-solid fa-truck-field',            6,  'Supplier directory and accounts'),
('purchase_orders',  'Purchase Orders',             'fa-solid fa-cart-shopping',          7,  'Procurement and purchase order management'),
('goods_receipts',   'Goods Receipts (GRN)',        'fa-solid fa-clipboard-check',        8,  'Material delivery intake and verification'),
('workforce',        'Workforce Management',        'fa-solid fa-id-badge',               9,  'Personnel, designations, and attendance'),
('risk',             'AI Risk Prediction',          'fa-solid fa-triangle-exclamation',   10, 'AI-powered risk assessment and EVM analysis'),
('ai_prediction',    'AI Construction Forecast',    'fa-solid fa-brain',                  11, 'Site image analysis and cost prediction'),
('reports',          'Reports & Exports',           'fa-solid fa-file-pdf',               12, 'PDF reports, CSV exports, and audit sheets'),
('chatbot',          'Construction Assistant',      'fa-solid fa-robot',                  13, 'AI chatbot for database queries'),
('user_management',  'User Management',             'fa-solid fa-users-gear',             14, 'User accounts, roles, and access control');

-- 5. Seed default role permissions
-- Admin: full access to everything
INSERT IGNORE INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
SELECT 'Admin', id, 1, 1, 1, 1 FROM system_modules;

-- Project Manager: broad access except user management
INSERT IGNORE INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
SELECT 'Project Manager', id, 1, 1, 1, 1
FROM system_modules WHERE module_key NOT IN ('user_management');

INSERT IGNORE INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
SELECT 'Project Manager', id, 0, 0, 0, 0
FROM system_modules WHERE module_key = 'user_management';

-- Site Supervisor: view most, create/edit tasks/inventory/workforce/goods_receipts, no delete on critical
INSERT IGNORE INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
SELECT 'Site Supervisor', id,
    1,
    CASE WHEN module_key IN ('tasks','inventory','workforce','goods_receipts','expenses','chatbot') THEN 1 ELSE 0 END,
    CASE WHEN module_key IN ('tasks','inventory','workforce','goods_receipts','expenses') THEN 1 ELSE 0 END,
    CASE WHEN module_key IN ('tasks','inventory') THEN 1 ELSE 0 END
FROM system_modules WHERE module_key NOT IN ('user_management');

INSERT IGNORE INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
SELECT 'Site Supervisor', id, 0, 0, 0, 0
FROM system_modules WHERE module_key = 'user_management';

-- Data Entry Staff: view dashboard/reports/chatbot, create/edit expenses/inventory/workforce
INSERT IGNORE INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
SELECT 'Data Entry Staff', id,
    CASE WHEN module_key IN ('dashboard','projects','tasks','expenses','inventory','suppliers','purchase_orders','goods_receipts','workforce','reports','chatbot') THEN 1 ELSE 0 END,
    CASE WHEN module_key IN ('expenses','inventory','workforce','goods_receipts') THEN 1 ELSE 0 END,
    CASE WHEN module_key IN ('expenses','inventory','workforce','goods_receipts') THEN 1 ELSE 0 END,
    0
FROM system_modules WHERE module_key NOT IN ('user_management');

INSERT IGNORE INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
SELECT 'Data Entry Staff', id, 0, 0, 0, 0
FROM system_modules WHERE module_key IN ('user_management','risk','ai_prediction')
AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role = 'Data Entry Staff' AND rp.module_id = system_modules.id);
