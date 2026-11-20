"""SQL-generated statistics for the admin analytics dashboard."""
from models.db import fetch_all, fetch_one


def summary():
    return fetch_one("""
        SELECT (SELECT COUNT(*) FROM users WHERE role = 'TOURIST')                       AS tourists,
               (SELECT COUNT(*) FROM destination)                                        AS destinations,
               (SELECT COUNT(*) FROM hotel)                                              AS hotels,
               (SELECT COUNT(*) FROM travel_agency WHERE is_active)                      AS agencies,
               (SELECT COUNT(*) FROM hotel_booking) + (SELECT COUNT(*) FROM event_booking) AS bookings,
               (SELECT COUNT(*) FROM trip WHERE status <> 'CANCELLED')                   AS trips,
               (SELECT IFNULL(SUM(amount),0) FROM payment WHERE status = 'SUCCESSFUL')   AS revenue,
               (SELECT IFNULL(SUM(amount),0) FROM payment WHERE status = 'PENDING')      AS pending_payments,
               (SELECT ROUND(AVG(rating),2) FROM review WHERE status = 'VISIBLE')        AS avg_rating,
               (SELECT COUNT(*) FROM review)                                             AS reviews""")


def monthly_trends(months=12):
    """Bookings and revenue per month for the last N months (zero-filled)."""
    rows = fetch_all("""
        WITH RECURSIVE m(month_start, n) AS (
            SELECT DATE_FORMAT(CURDATE() - INTERVAL :k MONTH, '%Y-%m-01'), 0
            UNION ALL
            SELECT DATE_FORMAT(month_start + INTERVAL 1 MONTH, '%Y-%m-01'), n + 1 FROM m WHERE n < :k)
        SELECT DATE_FORMAT(m.month_start, '%Y-%m') AS month,
               IFNULL(MAX(CASE WHEN s.booking_type = 'HOTEL' THEN s.total_bookings END), 0) AS hotel_bookings,
               IFNULL(MAX(CASE WHEN s.booking_type = 'EVENT' THEN s.total_bookings END), 0) AS event_bookings,
               IFNULL(SUM(s.revenue), 0)   AS revenue,
               IFNULL(SUM(s.cancelled), 0) AS cancellations
          FROM m
          LEFT JOIN Admin_Booking_Summary s ON s.month = DATE_FORMAT(m.month_start, '%Y-%m')
         GROUP BY m.month_start
         ORDER BY m.month_start""", k=months - 1)
    return rows


def revenue_by_destination(limit=10):
    return fetch_all("""
        SELECT d.name AS destination, SUM(p.amount) AS revenue, COUNT(*) AS paid_bookings
          FROM payment p
          LEFT JOIN hotel_booking hb ON hb.booking_id = p.hotel_booking_id
          LEFT JOIN hotel_room r     ON r.room_id = hb.room_id
          LEFT JOIN hotel h          ON h.hotel_id = r.hotel_id
          LEFT JOIN event_booking eb ON eb.booking_id = p.event_booking_id
          LEFT JOIN event e          ON e.event_id = eb.event_id
          JOIN destination d         ON d.destination_id = COALESCE(h.destination_id, e.destination_id)
         WHERE p.status = 'SUCCESSFUL'
         GROUP BY d.destination_id, d.name
         ORDER BY revenue DESC
         LIMIT :n""", n=limit)


def popular_destinations(limit=8):
    return fetch_all("SELECT * FROM Popular_Destinations ORDER BY popularity_index DESC LIMIT :n", n=limit)


def top_hotels(limit=5):
    return fetch_all("""
        SELECT h.hotel_id, h.name, d.name AS destination, h.star_rating, h.avg_rating, h.review_count
          FROM hotel h JOIN destination d ON d.destination_id = h.destination_id
         WHERE h.review_count > 0
         ORDER BY h.avg_rating DESC, h.review_count DESC LIMIT :n""", n=limit)


def top_attractions(limit=5):
    return fetch_all("""
        SELECT a.attraction_id, a.name, d.name AS destination, a.avg_rating, a.review_count
          FROM attraction a JOIN destination d ON d.destination_id = a.destination_id
         WHERE a.review_count > 0
         ORDER BY a.avg_rating DESC, a.review_count DESC, a.popularity_score DESC LIMIT :n""", n=limit)


def spending_stats():
    by_age = fetch_all("""
        SELECT age_group, COUNT(*) AS tourists, SUM(total_spent) AS total_spent,
               ROUND(AVG(total_spent), 2) AS avg_spent
          FROM Tourist_Spending GROUP BY age_group ORDER BY total_spent DESC""")
    top = fetch_all("SELECT user_id, full_name, city, age_group, bookings, total_spent, avg_booking_value "
                    "FROM Tourist_Spending ORDER BY total_spent DESC LIMIT 5")
    overall = fetch_one("""SELECT ROUND(AVG(total_spent),2) AS avg_per_tourist, MAX(total_spent) AS max_spent,
                                  ROUND(AVG(NULLIF(avg_booking_value,0)),2) AS avg_booking_value
                             FROM Tourist_Spending""")
    return {"by_age_group": by_age, "top_spenders": top, "overall": overall}


def payment_methods():
    return fetch_all("""SELECT method, COUNT(*) AS payments, SUM(amount) AS amount FROM payment
                         WHERE status = 'SUCCESSFUL' GROUP BY method ORDER BY amount DESC""")


def booking_status():
    return fetch_all("""SELECT booking_status AS status, COUNT(*) AS bookings FROM All_Bookings
                         GROUP BY booking_status""")


def category_interest():
    return fetch_all("""SELECT c.name AS category, COUNT(ui.user_id) AS tourists
                          FROM category c LEFT JOIN user_interest ui ON ui.category_id = c.category_id
                         GROUP BY c.category_id, c.name ORDER BY tourists DESC""")


def full_dashboard():
    return {
        "summary": summary(),
        "monthly": monthly_trends(),
        "revenue_by_destination": revenue_by_destination(),
        "popular_destinations": popular_destinations(),
        "top_hotels": top_hotels(),
        "top_attractions": top_attractions(),
        "spending": spending_stats(),
        "payment_methods": payment_methods(),
        "booking_status": booking_status(),
        "category_interest": category_interest(),
        "agency_ranking": fetch_all("SELECT * FROM Travel_Agency_Ranking ORDER BY agency_rank LIMIT 8"),
    }
