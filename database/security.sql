-- =====================================================================
--  security.sql  ::  database users, roles and privileges
--
--  Principle of least privilege - three separate accounts:
--    st_admin   : DBA / schema owner   -> ALL on smart_tourism
--    st_app     : used by Flask        -> DML + EXECUTE only (no DDL, no DROP)
--    st_report  : analysts / viva demo -> read-only on views
--
--  CHANGE THESE PASSWORDS before using anywhere except a lab machine,
--  and keep them only in backend/.env (which is git-ignored).
-- =====================================================================

-- Roles (MySQL 8) group privileges; users are then granted a role.
CREATE ROLE IF NOT EXISTS 'st_role_admin', 'st_role_app', 'st_role_report';

-- ---- admin role: full control of this one database only ----
GRANT ALL PRIVILEGES ON smart_tourism.* TO 'st_role_admin';

-- ---- application role: read/write data, call procedures, NO schema changes ----
-- Database-wide: read, insert and run stored procedures/functions.
GRANT SELECT, INSERT, EXECUTE ON smart_tourism.* TO 'st_role_app';
-- UPDATE / DELETE table by table, deliberately NOT on audit_log,
-- so the application can never rewrite the audit trail.
GRANT UPDATE, DELETE ON smart_tourism.category             TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.users                TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.user_interest        TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.destination          TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.attraction           TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.hotel                TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.hotel_room           TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.restaurant           TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.event                TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.travel_agency        TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.agency_service       TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.agency_availability  TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.agency_specialty     TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.trip                 TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.itinerary            TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.itinerary_item       TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.hotel_booking        TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.event_booking        TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.payment              TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.payment_transaction  TO 'st_role_app';
GRANT UPDATE, DELETE ON smart_tourism.review               TO 'st_role_app';

-- ---- report role: read-only, and only through the views ----
GRANT SELECT ON smart_tourism.Tourist_Trip_Summary  TO 'st_role_report';
GRANT SELECT ON smart_tourism.Hotel_Availability    TO 'st_role_report';
GRANT SELECT ON smart_tourism.Popular_Destinations  TO 'st_role_report';
GRANT SELECT ON smart_tourism.Admin_Booking_Summary TO 'st_role_report';
GRANT SELECT ON smart_tourism.Travel_Agency_Ranking TO 'st_role_report';
GRANT SELECT ON smart_tourism.Tourist_Spending      TO 'st_role_report';

-- ---- users ----
CREATE USER IF NOT EXISTS 'st_admin'@'localhost'  IDENTIFIED BY 'Admin@Pass123';
CREATE USER IF NOT EXISTS 'st_app'@'localhost'    IDENTIFIED BY 'App@Pass123';
CREATE USER IF NOT EXISTS 'st_report'@'localhost' IDENTIFIED BY 'Report@Pass123';

GRANT 'st_role_admin'  TO 'st_admin'@'localhost';
GRANT 'st_role_app'    TO 'st_app'@'localhost';
GRANT 'st_role_report' TO 'st_report'@'localhost';

SET DEFAULT ROLE 'st_role_admin'  TO 'st_admin'@'localhost';
SET DEFAULT ROLE 'st_role_app'    TO 'st_app'@'localhost';
SET DEFAULT ROLE 'st_role_report' TO 'st_report'@'localhost';

FLUSH PRIVILEGES;

-- ---- verify ----
-- SHOW GRANTS FOR 'st_app'@'localhost' USING 'st_role_app';
-- Logged in as st_app, this must FAIL (no DDL privilege):
--   DROP TABLE smart_tourism.review;
-- Logged in as st_report, this must FAIL (base tables are hidden):
--   SELECT * FROM smart_tourism.users;
