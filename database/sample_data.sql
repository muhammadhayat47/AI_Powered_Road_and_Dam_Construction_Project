-- ========================================================================
-- AI-Powered Road and Dam Construction Project Management System
-- Sample Demonstration Data for Academic Evaluation & FYP Viva
-- Author: Zimran Ahmad
-- ========================================================================

USE `road_dam_db`;

-- Clear existing data in correct foreign key order
DELETE FROM `risk_assessments`;
DELETE FROM `material_transactions`;
DELETE FROM `materials`;
DELETE FROM `expenses`;
DELETE FROM `tasks`;
DELETE FROM `projects`;
DELETE FROM `users`;

-- 1. Users (Passwords: Admin@123, Manager@123, Supervisor@123, Data@123)
-- Using scrypt hashes compatible with Werkzeug
INSERT INTO `users` (`id`, `username`, `email`, `password_hash`, `full_name`, `role`, `is_active`) VALUES
(1, 'admin', 'admin@construction.local', 'scrypt:32768:8:1$SzrkDTFsJvsaF7kQ$131d97ac71bb54fcf420e0005311bce595344e416d8d9fb7c963845eeb93a6c9edd2bdd7ec622c9c60760aa7e54b4c9d797cc07fed8bde0d8a02db56418667b6', 'Engr. Zimran Ahmad', 'Admin', 1),
(2, 'manager', 'manager@construction.local', 'scrypt:32768:8:1$SzrkDTFsJvsaF7kQ$131d97ac71bb54fcf420e0005311bce595344e416d8d9fb7c963845eeb93a6c9edd2bdd7ec622c9c60760aa7e54b4c9d797cc07fed8bde0d8a02db56418667b6', 'Tariq Mehmood', 'Project Manager', 1),
(3, 'supervisor', 'supervisor@construction.local', 'scrypt:32768:8:1$SzrkDTFsJvsaF7kQ$131d97ac71bb54fcf420e0005311bce595344e416d8d9fb7c963845eeb93a6c9edd2bdd7ec622c9c60760aa7e54b4c9d797cc07fed8bde0d8a02db56418667b6', 'Muhammad Bilal', 'Site Supervisor', 1),
(4, 'dataentry', 'dataentry@construction.local', 'scrypt:32768:8:1$SzrkDTFsJvsaF7kQ$131d97ac71bb54fcf420e0005311bce595344e416d8d9fb7c963845eeb93a6c9edd2bdd7ec622c9c60760aa7e54b4c9d797cc07fed8bde0d8a02db56418667b6', 'Ayesha Khan', 'Data Entry Staff', 1);

-- 2. Projects (3 Road Projects, 3 Dam Projects)
INSERT INTO `projects` 
(`id`, `code`, `name`, `type`, `description`, `location`, `approved_budget`, `start_date`, `planned_end_date`, `actual_end_date`, `status`, `overall_progress`, `road_length_km`, `dam_capacity_mcm`, `dam_type`, `created_by`) 
VALUES
(1, 'RD-2026-001', 'Karakoram Highway Section 4 Expansion', 'Road', 'Four-lane mountain terrain highway expansion with reinforced slope stabilization and culvert drainage.', 'Gilgit-Baltistan / KP Corridor', 85000000.00, '2026-01-15', '2026-11-30', NULL, 'Active', 64.00, 42.50, NULL, NULL, 1),
(2, 'RD-2026-002', 'Indus Highway Dualization (N-55) Link', 'Road', 'Dual carriageway construction and intersection grade separation with heavy asphalt binder course.', 'Kohat Pass - Peshawar District', 62000000.00, '2026-02-01', '2026-09-15', NULL, 'Delayed', 38.00, 31.20, NULL, NULL, 2),
(3, 'RD-2026-003', 'Swat Expressway Phase II Bypass Road', 'Road', 'Bypass highway segment including 3 flyovers, 6 underpasses, and stormwater retention ponds.', 'Chakdara to Fatehpur, Swat', 110000000.00, '2026-06-01', '2027-05-30', NULL, 'Planning', 10.00, 55.00, NULL, NULL, 2),
(4, 'DM-2026-001', 'Kurram Tangi Water Storage & Hydropower Dam', 'Dam', 'Multi-zone earth-fill embankment dam for irrigation command area and 83.4 MW clean hydroelectricity generation.', 'North Waziristan / Bannu Basin', 145000000.00, '2025-10-01', '2027-03-31', NULL, 'Active', 52.00, NULL, 148.00, 'Concrete Gravity & Embankment', 1),
(5, 'DM-2026-002', 'Mohmand Multi-Purpose River Dam Project', 'Dam', 'Concrete-faced rockfill dam (CFRD) on Swat River with dual diversion tunnels and gated chute spillway.', 'Swat River, Mohmand District', 280000000.00, '2025-08-15', '2027-12-31', NULL, 'Active', 45.50, NULL, 1293.00, 'Concrete-Faced Rockfill (CFRD)', 2),
(6, 'DM-2026-003', 'Gomal Zam Dam Canal Rehabilitation', 'Dam', 'Roller-compacted concrete dam spillway modernization and high-efficiency canal irrigation lining.', 'South Waziristan / Gomal River', 48000000.00, '2025-05-01', '2026-02-28', '2026-02-25', 'Completed', 100.00, NULL, 1140.00, 'Roller Compacted Concrete (RCC)', 1);

-- 3. Tasks (Detailed breakdown with pending, in progress, completed, and overdue tasks)
INSERT INTO `tasks`
(`id`, `project_id`, `task_name`, `wbs_phase`, `description`, `planned_start_date`, `planned_end_date`, `actual_start_date`, `actual_end_date`, `planned_progress`, `actual_progress`, `status`, `priority`, `assigned_to`)
VALUES
-- Karakoram Highway Tasks
(1, 1, 'Topographic Survey & Soil Boring Analysis', 'Site Survey & Geotechnical', 'Complete drone LiDAR mapping and core drill sampling along KM 0 to KM 42.', '2026-01-15', '2026-02-28', '2026-01-16', '2026-02-25', 100.00, 100.00, 'Completed', 'High', 3),
(2, 1, 'Rock Cut Blasting & Right-of-Way Earthwork', 'Excavation & Earthwork', 'Excavate hill slopes and stabilize hillside with rock bolts and shotcrete.', '2026-03-01', '2026-05-30', '2026-03-02', '2026-05-28', 100.00, 100.00, 'Completed', 'Critical', 3),
(3, 1, 'Sub-base Aggregate Placement & Compaction', 'Pavement Foundation', 'Deliver and compact 250mm crushed stone sub-base layer to 98% modified Proctor density.', '2026-06-01', '2026-08-15', '2026-06-05', NULL, 100.00, 85.00, 'In Progress', 'High', 3),
(4, 1, 'Reinforced Concrete Box Culverts (KM 12-28)', 'Drainage & Cross Structures', 'Cast in-situ double barrel box culverts for seasonal mountain torrent drainage.', '2026-07-01', '2026-09-30', '2026-07-10', NULL, 80.00, 65.00, 'In Progress', 'Medium', 3),
(5, 1, 'Asphalt Concrete Binder & Wearing Course', 'Paving & Surfacing', 'Superpave asphalt mix placement with computerized asphalt finisher.', '2026-09-01', '2026-11-15', NULL, NULL, 20.00, 0.00, 'Pending', 'Critical', 3),

-- Indus Highway Tasks (Demonstrating Delays and Overdue issues)
(6, 2, 'Right-of-Way Land Demarcation & Utility Relocation', 'Site Survey & Clearance', 'Coordinate with gas and electric authorities to shift overhead cables.', '2026-02-01', '2026-03-31', '2026-02-05', '2026-04-10', 100.00, 100.00, 'Completed', 'High', 3),
(7, 2, 'Subgrade Excavation & Embankment Filling', 'Earthwork & Grading', 'Clayey subgrade soil replacement and geotextile separator membrane installation.', '2026-04-01', '2026-06-30', '2026-04-12', NULL, 100.00, 70.00, 'Delayed', 'Critical', 3),
(8, 2, 'Bridge Pier Foundation Piling at Stream Crossing', 'Structural Works', 'Cast reinforced concrete bored piles down to bed rock depth of 22 meters.', '2026-05-15', '2026-08-30', '2026-06-01', NULL, 100.00, 45.00, 'Delayed', 'Critical', 3),
(9, 2, 'Granular Base Course Spreading KM 0 to 15', 'Pavement Foundation', 'Aggregate base layer distribution and heavy pneumatic vibratory rolling.', '2026-07-01', '2026-09-10', NULL, NULL, 60.00, 15.00, 'Delayed', 'High', 3),

-- Swat Expressway Tasks
(10, 3, 'Environmental Impact & Resettlement Verification', 'Planning & Clearances', 'Finalize environmental clearance and local community compensation records.', '2026-06-01', '2026-07-31', '2026-06-05', '2026-07-28', 100.00, 100.00, 'Completed', 'Medium', 2),
(11, 3, 'Flyover Substructure Piling Mobilization', 'Structural Works', 'Mobilize hydraulic rotary drilling rigs and bentonite slurry ponds.', '2026-08-01', '2026-10-31', '2026-08-10', NULL, 50.00, 30.00, 'In Progress', 'High', 3),

-- Kurram Tangi Dam Tasks
(12, 4, 'Left Bank Diversion Tunnel Excavation', 'River Diversion', 'Drill and blast circular tunnel (diameter 6.5m) to divert river discharge.', '2025-10-01', '2026-03-31', '2025-10-05', '2026-03-28', 100.00, 100.00, 'Completed', 'Critical', 3),
(13, 4, 'Upstream & Downstream Cofferdam Construction', 'River Diversion', 'Erect temporary earthfill coffer dams with impermeable bentonite cut-off wall.', '2026-02-01', '2026-05-15', '2026-02-10', '2026-05-10', 100.00, 100.00, 'Completed', 'High', 3),
(14, 4, 'Main Dam Foundation Grouting Curtain', 'Foundation Engineering', 'High pressure cement grouting into bedrock fractures to ensure water tightness.', '2026-05-01', '2026-09-30', '2026-05-05', NULL, 100.00, 80.00, 'In Progress', 'Critical', 3),
(15, 4, 'Spillway Ogee Crest & Chute Concrete Works', 'Spillway & Hydraulic', 'Pour reinforced concrete for ogee weir crest and radial gate piers.', '2026-07-01', '2026-12-15', '2026-07-15', NULL, 60.00, 40.00, 'In Progress', 'High', 3),
(16, 4, 'Penstock Steel Lining & Turbine Pit Concreting', 'Powerhouse Civil', 'Assemble fabricated ASTM A516 steel penstock shells and concrete backfill.', '2026-09-01', '2027-02-28', NULL, NULL, 15.00, 0.00, 'Pending', 'Medium', 3),

-- Mohmand Dam Tasks
(17, 5, 'River Diversion Tunnels Boring & Concrete Invert', 'River Diversion', 'Complete twin 15-meter diameter diversion tunnels with RCC lining.', '2025-08-15', '2026-04-30', '2025-08-20', '2026-04-20', 100.00, 100.00, 'Completed', 'Critical', 3),
(18, 5, 'Rock Quarrying & Crushing for CFRD Embankment', 'Materials Processing', 'Blast and quarry granite rockfill zones 1A, 2B, and 3C for dam embankment.', '2026-01-10', '2026-10-31', '2026-01-15', NULL, 85.00, 68.00, 'In Progress', 'High', 3),
(19, 5, 'Plinth Beam Concrete Casting along Abutments', 'Foundation Engineering', 'Anchor concrete toe slab to bedrock with 32mm dowels and grout.', '2026-04-01', '2026-08-31', '2026-04-10', NULL, 100.00, 80.00, 'In Progress', 'Critical', 3),
(20, 5, 'Spillway Flip Bucket & Plunge Pool Excavation', 'Hydraulic Works', 'Deep bedrock excavation for energy dissipation basin beneath spillway.', '2026-06-01', '2026-11-30', '2026-06-15', NULL, 60.00, 35.00, 'In Progress', 'High', 3),

-- Gomal Zam Dam Tasks (Completed)
(21, 6, 'Spillway Gate Actuator Overhaul', 'Mechanical & Hydraulic', 'Refurbish hydraulic cylinders and test automated spillway crest gates.', '2025-05-01', '2025-09-30', '2025-05-05', '2025-09-20', 100.00, 100.00, 'Completed', 'High', 1),
(22, 6, 'Canal Section 1 to 5 Concrete Lining', 'Irrigation Infrastructure', 'Place precast concrete slabs along main distributor canal banks.', '2025-08-01', '2026-02-25', '2025-08-05', '2026-02-22', 100.00, 100.00, 'Completed', 'High', 1);

-- 4. Expenses (Realistic distribution across categories)
INSERT INTO `expenses`
(`id`, `project_id`, `expense_date`, `category`, `amount`, `invoice_number`, `description`, `recorded_by`)
VALUES
-- Karakoram Highway Expenses (Total: ~54,850,000 against 85M budget -> ~64.5% utilization)
(1, 1, '2026-01-20', 'Permits & Environmental', 1850000.00, 'INV-KP-0101', 'Geological survey permissions and explosive blasting safety permit fees', 4),
(2, 1, '2026-02-15', 'Heavy Equipment & Machinery', 9400000.00, 'INV-CAT-8821', 'Heavy hydraulic crawler excavators, rock drills, and dump trucks lease', 4),
(3, 1, '2026-03-25', 'Raw Construction Materials', 16200000.00, 'INV-CEM-4402', '5,000 bags OPC cement and 450 metric tons Grade 60 steel rebars', 4),
(4, 1, '2026-04-18', 'Labor & Workforce', 8100000.00, 'INV-PAY-2026-04', 'Skilled heavy machine operators, engineers, and site workforce payroll', 4),
(5, 1, '2026-06-10', 'Fuel & Logistics', 6800000.00, 'INV-PSO-5519', 'Bulk high-density diesel for mountain site earthmoving fleet', 4),
(6, 1, '2026-07-22', 'Subcontractors', 12500000.00, 'INV-SUB-091', 'Subcontractor contract for precast concrete box culvert installations', 4),

-- Indus Highway Expenses (Total: ~48,200,000 against 62M budget -> ~77.7% utilization while only 38% progress! Cost overrun warning!)
(7, 2, '2026-02-10', 'Permits & Environmental', 2200000.00, 'INV-IND-001', 'Highway land acquisition alignment survey and utility relocation charges', 4),
(8, 2, '2026-03-20', 'Heavy Equipment & Machinery', 11500000.00, 'INV-IND-002', 'Vibratory road rollers, motor graders, and earth hauling dumpers', 4),
(9, 2, '2026-05-15', 'Raw Construction Materials', 18600000.00, 'INV-IND-003', 'Crushed stone aggregates, sub-base material, and deformed steel reinforcement', 4),
(10, 2, '2026-06-30', 'Labor & Workforce', 7900000.00, 'INV-IND-004', 'Site supervisory engineers, surveyors, and equipment operators payroll', 4),
(11, 2, '2026-08-10', 'Fuel & Logistics', 8000000.00, 'INV-IND-005', 'Diesel fuel supply and heavy equipment transport mobilization', 4),

-- Swat Expressway Expenses (Total: ~9,200,000 against 110M budget -> ~8.3% utilization)
(12, 3, '2026-06-15', 'Permits & Environmental', 3200000.00, 'INV-SWT-101', 'Environmental protection agency clearance & community NOC compliance', 4),
(13, 3, '2026-07-20', 'Heavy Equipment & Machinery', 6000000.00, 'INV-SWT-102', 'Foundation piling equipment mobilization and site setup', 4),

-- Kurram Tangi Dam Expenses (Total: ~76,500,000 against 145M budget -> ~52.7% utilization)
(14, 4, '2025-10-25', 'Permits & Environmental', 4500000.00, 'INV-KTD-01', 'Water basin environmental monitoring and river diversion statutory approval', 4),
(15, 4, '2025-12-18', 'Heavy Equipment & Machinery', 18500000.00, 'INV-KTD-02', 'Tunnel boring jumbo drills, shotcrete robotic arms, and mucking trucks', 4),
(16, 4, '2026-03-12', 'Raw Construction Materials', 28000000.00, 'INV-KTD-03', 'Low-heat Portland cement, micro-silica, and high-tensile steel rebars', 4),
(17, 4, '2026-05-20', 'Labor & Workforce', 14500000.00, 'INV-KTD-04', 'Tunneling miners, geologists, concrete crews, and site management salaries', 4),
(18, 4, '2026-07-15', 'Subcontractors', 11000000.00, 'INV-KTD-05', 'Specialized deep curtain grouting subcontractor invoice', 4),

-- Mohmand Dam Expenses (Total: ~124,000,000 against 280M budget -> ~44.3% utilization)
(19, 5, '2025-09-10', 'Permits & Environmental', 8000000.00, 'INV-MD-01', 'River basin diversion permit, forest land clearance, and explosive storage magazine licenses', 4),
(20, 5, '2025-11-20', 'Heavy Equipment & Machinery', 35000000.00, 'INV-MD-02', 'High-tonnage hydraulic excavators, vibrating rollers, and rock drilling units', 4),
(21, 5, '2026-02-28', 'Raw Construction Materials', 46000000.00, 'INV-MD-03', 'Bulk sulfate-resistant cement, Grade 75 tie bars, and plinth waterproofing membranes', 4),
(22, 5, '2026-06-15', 'Fuel & Logistics', 19000000.00, 'INV-MD-04', 'Fleet diesel supply depot contract for round-the-clock excavation operations', 4),
(23, 5, '2026-08-01', 'Labor & Workforce', 16000000.00, 'INV-MD-05', 'Engineering staff, safety inspectors, and skilled machine operators payroll', 4),

-- Gomal Zam Dam Expenses (Total: ~46,800,000 against 48M budget -> ~97.5% completed)
(24, 6, '2025-06-10', 'Subcontractors', 24000000.00, 'INV-GZD-01', 'Precast canal lining fabrication and installation contract', 4),
(25, 6, '2025-10-15', 'Heavy Equipment & Machinery', 14000000.00, 'INV-GZD-02', 'Mobile cranes, hydraulic lifting jacks, and canal paving machines', 4),
(26, 6, '2026-01-20', 'Safety & Inspection', 8800000.00, 'INV-GZD-03', 'Spillway high-pressure hydraulic testing, sonar bathymetric survey, and final commissioning', 4);

-- 5. Materials (Construction items, some low stock to demonstrate inventory alerts)
INSERT INTO `materials`
(`id`, `item_code`, `name`, `category`, `unit`, `current_stock`, `minimum_threshold`, `unit_price`, `storage_location`, `supplier`)
VALUES
(1, 'MAT-CEM-01', 'Ordinary Portland Cement (OPC Grade 53)', 'Binding Agents', 'Bags (50kg)', 340.00, 1000.00, 1350.00, 'Central Warehouse Bay 1', 'Fauji Cement Company Ltd'),
(2, 'MAT-STL-02', 'Deformed High-Yield Steel Rebars (Grade 60)', 'Structural Steel', 'Metric Tons', 82.50, 40.00, 245000.00, 'Open Yard Sector A', 'Mughal Steel Mills'),
(3, 'MAT-AGG-03', 'Crushed Stone Aggregate (20mm Sub-base)', 'Aggregates & Sand', 'Cubic Meters', 1450.00, 500.00, 3200.00, 'Quarry Crushing Yard B', 'Margalla Aggregate Suppliers'),
(4, 'MAT-BIT-04', 'Heavy Penetration Bitumen Grade 60/70', 'Bitumen & Paving', 'Metric Tons', 18.00, 50.00, 195000.00, 'Heated Storage Terminal 2', 'Attock Petroleum Ltd'),
(5, 'MAT-SND-05', 'Washed River Sand (Fine Aggregate)', 'Aggregates & Sand', 'Cubic Meters', 920.00, 300.00, 2100.00, 'Aggregate Stockpile Yard', 'Chenab River Sand Mining Corp'),
(6, 'MAT-DSL-06', 'High-Density Diesel Machine Fuel', 'Fuel & Lubricants', 'Liters', 4200.00, 10000.00, 275.00, 'Underground Fuel Depot C', 'Pakistan State Oil (PSO)'),
(7, 'MAT-GEO-07', 'Non-Woven Geotextile Membrane (400 GSM)', 'Earthwork Geosynthetics', 'Square Meters', 5400.00, 1500.00, 450.00, 'Dry Warehouse Shelf D-4', 'Pak Geosynthetics Ltd'),
(8, 'MAT-ADM-08', 'Superplasticizer Concrete Retarding Admixture', 'Hydraulic & Spillway Parts', 'Liters', 2800.00, 800.00, 680.00, 'Chemical Storage Unit 3', 'Sika Construction Chemicals');

-- 6. Material Transactions (Recent Stock Movements)
INSERT INTO `material_transactions`
(`id`, `material_id`, `project_id`, `transaction_type`, `quantity`, `transaction_date`, `notes`, `performed_by`)
VALUES
(1, 1, 1, 'Stock Out', 500.00, '2026-08-01', 'Dispatched for Karakoram Highway culvert concrete works', 3),
(2, 2, 4, 'Stock Out', 35.00, '2026-08-05', 'Steel reinforcement for Kurram Tangi Dam spillway pier framing', 3),
(3, 4, 1, 'Stock Out', 40.00, '2026-08-10', 'Asphalt binder batch mixing for N-35 test section', 3),
(4, 6, 2, 'Stock Out', 6500.00, '2026-08-12', 'Refueled 14 earth-moving excavators and dump trucks', 3),
(5, 3, 2, 'Stock In', 600.00, '2026-08-15', 'Delivered from quarry for Indus Highway sub-base compaction', 4),
(6, 1, 1, 'Stock In', 400.00, '2026-08-20', 'Weekly cement consignment delivery', 4);

-- 7. Initial Risk Assessments (Historical baseline records)
INSERT INTO `risk_assessments`
(`id`, `project_id`, `assessment_date`, `budget_risk_level`, `budget_risk_score`, `budget_risk_factors`, `schedule_risk_level`, `schedule_risk_score`, `schedule_risk_factors`, `ml_budget_risk`, `ml_schedule_risk`, `overall_risk_status`, `recommendations`, `assessed_by`)
VALUES
(1, 1, '2026-08-20 10:30:00', 'Low', 28.50, 'Budget utilization (64.5%) closely matches earned physical progress (64.0%). CPI = 0.99. No major budget deviation detected.', 'Low', 32.00, 'Schedule Performance Index SPI = 0.94. Mountain terrain tasks progressing on track with manageable minor weather delays.', 'Low', 'Low', 'Low', 'Maintain weekly monitoring of box culvert concrete curing times and bitumen supply stocks.', 1),
(2, 2, '2026-08-22 14:15:00', 'High', 78.40, 'Budget utilization is 77.7% while physical progress is only 38.0%. Cost Performance Index CPI = 0.49 indicates severe financial burn rate overrun.', 'High', 84.20, 'Schedule delay detected. Progress variance is -22.0% behind plan. 3 critical path tasks are overdue including bridge pier foundations.', 'High', 'High', 'High', 'Urgent management intervention required: renegotiate subgrade material deliveries, add secondary work shift, and audit equipment idle hours.', 2),
(3, 4, '2026-08-25 09:00:00', 'Medium', 44.00, 'Budget utilization (52.7%) is slightly ahead of physical progress (52.0%). CPI = 0.98. Grouting slurry expenditure elevated due to unexpected rock fissures.', 'Medium', 48.50, 'SPI = 0.92. Diversion tunnels completed on schedule; spillway foundation progressing steadily with minor rock stabilization delays.', 'Medium', 'Medium', 'Medium', 'Accelerate plinth beam concrete pours before winter freezing temperatures set in.', 2);
