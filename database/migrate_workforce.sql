-- ============================================================
-- Workforce & Personnel Management Module — DB Migration
-- Run this script once against road_dam_db
-- ============================================================

CREATE TABLE IF NOT EXISTS designations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    category VARCHAR(50),
    description TEXT,
    default_employment_type ENUM('Permanent','Contract','Temporary','Daily Wage') NULL,
    status ENUM('Active','Inactive') DEFAULT 'Active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS personnel (
    id INT AUTO_INCREMENT PRIMARY KEY,
    personnel_id VARCHAR(25) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    photo VARCHAR(255) NULL,
    father_guardian VARCHAR(150),
    phone VARCHAR(20) NOT NULL,
    email VARCHAR(120),
    address TEXT,
    emergency_contact VARCHAR(20),
    designation_id INT NOT NULL,
    department VARCHAR(100),
    project_id INT NULL,
    employment_type ENUM('Permanent','Contract','Temporary','Daily Wage') NOT NULL,
    joining_date DATE NOT NULL,
    salary DECIMAL(12,2) NULL,
    status ENUM('Active','On Leave','Inactive') DEFAULT 'Active',
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (designation_id) REFERENCES designations(id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    personnel_id INT NOT NULL,
    project_id INT NOT NULL,
    work_date DATE NOT NULL,
    status ENUM('Present','Absent','Half Day','Leave') NOT NULL,
    hours_worked DECIMAL(5,2) NULL,
    overtime_hours DECIMAL(5,2) NULL,
    description TEXT,
    recorded_by INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_attendance (personnel_id, project_id, work_date),
    FOREIGN KEY (personnel_id) REFERENCES personnel(id) ON DELETE CASCADE,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (recorded_by) REFERENCES users(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ── Seed default designations ───────────────────────────────
INSERT IGNORE INTO designations (name, category) VALUES
('General Labour',              'Labour'),
('Skilled Labour',              'Labour'),
('Mason',                       'Trade'),
('Carpenter',                   'Trade'),
('Steel Fixer',                 'Trade'),
('Electrician',                 'Trade'),
('Plumber',                     'Trade'),
('Machine Operator',            'Equipment'),
('Heavy Equipment Operator',    'Equipment'),
('Driver',                      'Support'),
('Site Supervisor',             'Supervision'),
('Civil Engineer',              'Engineering'),
('Site Engineer',               'Engineering'),
('Surveyor',                    'Engineering'),
('Safety Officer',              'HSE'),
('Quality Control Engineer',    'Engineering'),
('Project Manager',             'Management'),
('Contractor',                  'Management'),
('Storekeeper',                 'Administration'),
('Accountant',                  'Administration'),
('Other',                       'General');
