-- Add this example to an existing sample catalog without resetting any data.
INSERT INTO destination (name, city, state, category_id, description, avg_daily_cost)
SELECT 'Agatti Island', 'Agatti', 'Lakshadweep', category_id,
       'A coral island with a lagoon, sandy beaches and air connections to the mainland.',
       3000 FROM category WHERE name = 'Beach'
ON DUPLICATE KEY UPDATE destination_id = destination.destination_id;
