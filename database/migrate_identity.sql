-- ============================================================
-- Personnel Identity Fields Migration
-- Compatible with MySQL 8.x / MariaDB
-- Adds CNIC, Passport Number, Passport Expiry, and Nationality
-- ============================================================

ALTER TABLE personnel
  ADD COLUMN cnic VARCHAR(15) NULL AFTER emergency_contact,
  ADD COLUMN passport_number VARCHAR(20) NULL AFTER cnic,
  ADD COLUMN passport_expiry DATE NULL AFTER passport_number,
  ADD COLUMN nationality VARCHAR(50) NULL DEFAULT 'Pakistani' AFTER passport_expiry;

ALTER TABLE personnel
  ADD UNIQUE KEY uq_personnel_cnic (cnic),
  ADD UNIQUE KEY uq_personnel_passport (passport_number);
