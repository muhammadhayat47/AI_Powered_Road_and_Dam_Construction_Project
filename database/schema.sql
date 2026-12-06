-- ========================================================================
-- AI-Powered Road and Dam Construction Project Management System
-- Database Schema for MySQL 8.0+
-- Final Year Project (FYP) - University of Peshawar / GPCL
-- Author: Zimran Ahmad
-- ========================================================================

CREATE DATABASE IF NOT EXISTS `road_dam_db`
DEFAULT CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;

USE `road_dam_db`;

-- 1. Users Table
DROP TABLE IF EXISTS `risk_assessments`;
DROP TABLE IF EXISTS `material_transactions`;
DROP TABLE IF EXISTS `materials`;
DROP TABLE IF EXISTS `expenses`;
DROP TABLE IF EXISTS `tasks`;
DROP TABLE IF EXISTS `projects`;
DROP TABLE IF EXISTS `users`;

CREATE TABLE `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `username` VARCHAR(50) NOT NULL UNIQUE,
    `email` VARCHAR(100) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
    `full_name` VARCHAR(100) NOT NULL,
    `role` ENUM('Admin', 'Project Manager', 'Site Supervisor', 'Data Entry Staff') NOT NULL DEFAULT 'Site Supervisor',
    `is_active` BOOLEAN NOT NULL DEFAULT TRUE,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_user_role` (`role`),
    INDEX `idx_user_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Construction Projects Table (Supports both Road and Dam projects)
CREATE TABLE `projects` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `code` VARCHAR(30) NOT NULL UNIQUE,
    `name` VARCHAR(150) NOT NULL,
    `type` ENUM('Road', 'Dam') NOT NULL,
    `description` TEXT,
    `location` VARCHAR(150) NOT NULL,
    `approved_budget` DECIMAL(15, 2) NOT NULL CHECK (`approved_budget` > 0),
    `start_date` DATE NOT NULL,
    `planned_end_date` DATE NOT NULL,
    `actual_end_date` DATE NULL,
    `status` ENUM('Planning', 'Active', 'On Hold', 'Completed', 'Delayed') NOT NULL DEFAULT 'Planning',
    `overall_progress` DECIMAL(5, 2) NOT NULL DEFAULT 0.00 CHECK (`overall_progress` >= 0 AND `overall_progress` <= 100),
    -- Road-specific attributes
    `road_length_km` DECIMAL(8, 2) NULL,
    -- Dam-specific attributes
    `dam_capacity_mcm` DECIMAL(12, 2) NULL COMMENT 'Reservoir capacity in Million Cubic Meters',
    `dam_type` VARCHAR(60) NULL COMMENT 'e.g. Gravity, Embankment, Arch, Rockfill',
    `created_by` INT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `fk_projects_created_by` FOREIGN KEY (`created_by`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_project_type` (`type`),
    INDEX `idx_project_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Tasks and Schedule Management Table
CREATE TABLE `tasks` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `project_id` INT NOT NULL,
    `task_name` VARCHAR(150) NOT NULL,
    `wbs_phase` VARCHAR(80) NOT NULL COMMENT 'Work Breakdown Structure Phase',
    `description` TEXT,
    `planned_start_date` DATE NOT NULL,
    `planned_end_date` DATE NOT NULL,
    `actual_start_date` DATE NULL,
    `actual_end_date` DATE NULL,
    `planned_progress` DECIMAL(5, 2) NOT NULL DEFAULT 0.00 CHECK (`planned_progress` >= 0 AND `planned_progress` <= 100),
    `actual_progress` DECIMAL(5, 2) NOT NULL DEFAULT 0.00 CHECK (`actual_progress` >= 0 AND `actual_progress` <= 100),
    `status` ENUM('Pending', 'In Progress', 'Completed', 'Delayed') NOT NULL DEFAULT 'Pending',
    `priority` ENUM('Low', 'Medium', 'High', 'Critical') NOT NULL DEFAULT 'Medium',
    `assigned_to` INT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `fk_tasks_project` FOREIGN KEY (`project_id`) REFERENCES `projects`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_tasks_assigned_to` FOREIGN KEY (`assigned_to`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_task_project` (`project_id`),
    INDEX `idx_task_status` (`status`),
    INDEX `idx_task_planned_end` (`planned_end_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Budget and Expenses Table
CREATE TABLE `expenses` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `project_id` INT NOT NULL,
    `expense_date` DATE NOT NULL,
    `category` ENUM(
        'Labor & Workforce',
        'Heavy Equipment & Machinery',
        'Raw Construction Materials',
        'Subcontractors',
        'Permits & Environmental',
        'Fuel & Logistics',
        'Safety & Inspection',
        'Miscellaneous'
    ) NOT NULL,
    `amount` DECIMAL(15, 2) NOT NULL CHECK (`amount` > 0),
    `invoice_number` VARCHAR(60) NULL,
    `description` TEXT NULL,
    `recorded_by` INT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_expenses_project` FOREIGN KEY (`project_id`) REFERENCES `projects`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_expenses_recorded_by` FOREIGN KEY (`recorded_by`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_expense_project` (`project_id`),
    INDEX `idx_expense_category` (`category`),
    INDEX `idx_expense_date` (`expense_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Materials Inventory Table
CREATE TABLE `materials` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `item_code` VARCHAR(40) NOT NULL UNIQUE,
    `name` VARCHAR(120) NOT NULL,
    `category` VARCHAR(60) NOT NULL,
    `unit` VARCHAR(30) NOT NULL,
    `current_stock` DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    `minimum_threshold` DECIMAL(12, 2) NOT NULL DEFAULT 10.00,
    `unit_price` DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    `storage_location` VARCHAR(120) NULL,
    `supplier` VARCHAR(120) NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX `idx_material_code` (`item_code`),
    INDEX `idx_material_stock` (`current_stock`, `minimum_threshold`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Material Inventory Transactions (Stock In / Stock Out log)
CREATE TABLE `material_transactions` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `material_id` INT NOT NULL,
    `project_id` INT NULL,
    `transaction_type` ENUM('Stock In', 'Stock Out', 'Adjustment') NOT NULL,
    `quantity` DECIMAL(12, 2) NOT NULL CHECK (`quantity` > 0),
    `transaction_date` DATE NOT NULL,
    `notes` VARCHAR(255) NULL,
    `performed_by` INT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_mat_trans_material` FOREIGN KEY (`material_id`) REFERENCES `materials`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_mat_trans_project` FOREIGN KEY (`project_id`) REFERENCES `projects`(`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_mat_trans_user` FOREIGN KEY (`performed_by`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_trans_material` (`material_id`),
    INDEX `idx_trans_date` (`transaction_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Risk Assessments Table
CREATE TABLE `risk_assessments` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `project_id` INT NOT NULL,
    `assessment_date` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `budget_risk_level` ENUM('Low', 'Medium', 'High') NOT NULL,
    `budget_risk_score` DECIMAL(5, 2) NOT NULL COMMENT 'Scale 0-100',
    `budget_risk_factors` TEXT NOT NULL,
    `schedule_risk_level` ENUM('Low', 'Medium', 'High') NOT NULL,
    `schedule_risk_score` DECIMAL(5, 2) NOT NULL COMMENT 'Scale 0-100',
    `schedule_risk_factors` TEXT NOT NULL,
    `ml_budget_risk` VARCHAR(20) NULL,
    `ml_schedule_risk` VARCHAR(20) NULL,
    `overall_risk_status` ENUM('Low', 'Medium', 'High') NOT NULL,
    `recommendations` TEXT NULL,
    `assessed_by` INT NULL,
    CONSTRAINT `fk_risk_project` FOREIGN KEY (`project_id`) REFERENCES `projects`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_risk_user` FOREIGN KEY (`assessed_by`) REFERENCES `users`(`id`) ON DELETE SET NULL,
    INDEX `idx_risk_project` (`project_id`),
    INDEX `idx_risk_date` (`assessment_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
