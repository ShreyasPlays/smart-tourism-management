"""
Entity definitions used by the generic admin CRUD API and the admin UI.

Each entity whitelists the columns an administrator may create/edit, so
the API can never write to an unexpected column (and table/column names
are never taken from user input). Trigger-maintained columns such as
avg_rating, review_count, available_rooms and tickets_available are
shown read-only.

Field keys:  name, label, type (text|textarea|number|int|date|time|bool|select|ref|email|password),
             required, options (for select), ref (entity for a foreign key dropdown), readonly, min, max
"""

def F(name, label, type="text", **kw):
    return {"name": name, "label": label, "type": type, **kw}


ENTITIES = {
    "users": {
        "singular": "user", "label": "Tourists & Users", "table": "users", "pk": "user_id", "icon": "people",
        "list_sql": """SELECT u.user_id, u.full_name, u.email, u.phone, u.city, u.date_of_birth,
                              fn_age_group(u.date_of_birth) AS age_group, u.role, u.is_active, u.created_at,
                              (SELECT COUNT(*) FROM All_Bookings b WHERE b.user_id = u.user_id) AS bookings
                         FROM users u""",
        "search": ["u.full_name", "u.email", "u.city"],
        "columns": ["user_id", "full_name", "email", "city", "age_group", "role", "is_active", "bookings"],
        "fields": [F("full_name", "Full name", required=True), F("email", "Email", "email", required=True),
                   F("password", "Password (new users only)", "password"),
                   F("phone", "Phone"), F("date_of_birth", "Date of birth", "date", required=True),
                   F("gender", "Gender", "select", options=["Male", "Female", "Other"]), F("city", "City"),
                   F("role", "Role", "select", options=["TOURIST", "ADMIN"], required=True),
                   F("is_active", "Active", "bool")],
    },
    "categories": {
        "singular": "category", "label": "Categories", "table": "category", "pk": "category_id", "icon": "tags",
        "list_sql": "SELECT c.* FROM category c", "search": ["c.name"],
        "columns": ["category_id", "name", "icon"],
        "fields": [F("name", "Name", required=True), F("icon", "Bootstrap icon name")],
    },
    "destinations": {
        "singular": "destination", "label": "Destinations", "table": "destination", "pk": "destination_id", "icon": "geo-alt",
        "list_sql": """SELECT d.*, c.name AS category FROM destination d
                         JOIN category c ON c.category_id = d.category_id""",
        "search": ["d.name", "d.city", "d.state"],
        "columns": ["destination_id", "name", "city", "state", "category", "avg_daily_cost", "popularity_score",
                    "avg_rating", "review_count", "is_featured"],
        "fields": [F("name", "Name", required=True), F("city", "City", required=True),
                   F("state", "State", required=True), F("country", "Country"),
                   F("category_id", "Main category", "ref", ref="categories", required=True),
                   F("description", "Description", "textarea"), F("best_time_to_visit", "Best time to visit"),
                   F("avg_daily_cost", "Avg daily cost / person (Rs.)", "number", required=True, min=1),
                   F("popularity_score", "Popularity (0-100)", "int", min=0, max=100),
                   F("is_featured", "Featured on home page", "bool"),
                   F("avg_rating", "Average rating", "number", readonly=True),
                   F("review_count", "Reviews", "int", readonly=True)],
    },
    "attractions": {
        "singular": "attraction", "label": "Attractions", "table": "attraction", "pk": "attraction_id", "icon": "camera",
        "list_sql": """SELECT a.*, d.name AS destination, c.name AS category FROM attraction a
                         JOIN destination d ON d.destination_id = a.destination_id
                         JOIN category c ON c.category_id = a.category_id""",
        "search": ["a.name", "d.name"], "filter": {"destination_id": "a.destination_id"},
        "columns": ["attraction_id", "name", "destination", "category", "entry_fee", "opening_time",
                    "closing_time", "avg_rating", "review_count"],
        "fields": [F("destination_id", "Destination", "ref", ref="destinations", required=True),
                   F("name", "Name", required=True), F("category_id", "Category", "ref", ref="categories", required=True),
                   F("description", "Description", "textarea"),
                   F("entry_fee", "Entry fee (Rs.)", "number", min=0),
                   F("opening_time", "Opens", "time"), F("closing_time", "Closes", "time"),
                   F("visit_hours", "Typical visit (hours)", "number", min=0.5, max=12),
                   F("popularity_score", "Popularity (0-100)", "int", min=0, max=100),
                   F("avg_rating", "Average rating", "number", readonly=True)],
    },
    "hotels": {
        "singular": "hotel", "label": "Hotels", "table": "hotel", "pk": "hotel_id", "icon": "building",
        "list_sql": """SELECT h.*, d.name AS destination,
                              (SELECT COUNT(*) FROM hotel_room r WHERE r.hotel_id = h.hotel_id) AS room_types
                         FROM hotel h JOIN destination d ON d.destination_id = h.destination_id""",
        "search": ["h.name", "d.name"], "filter": {"destination_id": "h.destination_id"},
        "columns": ["hotel_id", "name", "destination", "star_rating", "avg_rating", "review_count", "room_types"],
        "fields": [F("destination_id", "Destination", "ref", ref="destinations", required=True),
                   F("name", "Name", required=True), F("address", "Address"),
                   F("star_rating", "Star rating", "int", required=True, min=1, max=5),
                   F("phone", "Phone"), F("description", "Description", "textarea"),
                   F("avg_rating", "Guest rating", "number", readonly=True)],
    },
    "rooms": {
        "singular": "room type", "label": "Hotel Rooms", "table": "hotel_room", "pk": "room_id", "icon": "door-open",
        "list_sql": """SELECT r.*, h.name AS hotel, d.name AS destination FROM hotel_room r
                         JOIN hotel h ON h.hotel_id = r.hotel_id
                         JOIN destination d ON d.destination_id = h.destination_id""",
        "search": ["h.name", "d.name", "r.room_type"], "filter": {"hotel_id": "r.hotel_id"},
        "columns": ["room_id", "hotel", "destination", "room_type", "price_per_night", "capacity",
                    "total_rooms", "available_rooms"],
        "fields": [F("hotel_id", "Hotel", "ref", ref="hotels", required=True),
                   F("room_type", "Room type", "select", options=["Standard", "Deluxe", "Suite", "Family"], required=True),
                   F("price_per_night", "Price / night (Rs.)", "number", required=True, min=1),
                   F("capacity", "Guests per room", "int", min=1, max=10),
                   F("total_rooms", "Total rooms", "int", required=True, min=0, max=1000),
                   F("available_rooms", "Available (auto)", "int", readonly=True)],
    },
    "restaurants": {
        "singular": "restaurant", "label": "Restaurants", "table": "restaurant", "pk": "restaurant_id", "icon": "cup-hot",
        "list_sql": """SELECT r.*, d.name AS destination FROM restaurant r
                         JOIN destination d ON d.destination_id = r.destination_id""",
        "search": ["r.name", "r.cuisine", "d.name"], "filter": {"destination_id": "r.destination_id"},
        "columns": ["restaurant_id", "name", "destination", "cuisine", "price_range", "avg_cost_for_two",
                    "is_pure_veg", "avg_rating"],
        "fields": [F("destination_id", "Destination", "ref", ref="destinations", required=True),
                   F("name", "Name", required=True), F("cuisine", "Cuisine", required=True),
                   F("price_range", "Price range", "select", options=["Budget", "Mid-range", "Premium"], required=True),
                   F("avg_cost_for_two", "Avg cost for two (Rs.)", "number", required=True, min=1),
                   F("is_pure_veg", "Pure vegetarian", "bool"), F("address", "Address"),
                   F("opening_time", "Opens", "time"), F("closing_time", "Closes", "time"),
                   F("avg_rating", "Average rating", "number", readonly=True)],
    },
    "events": {
        "singular": "event", "label": "Events", "table": "event", "pk": "event_id", "icon": "calendar-event",
        "list_sql": """SELECT e.*, d.name AS destination, c.name AS category FROM event e
                         JOIN destination d ON d.destination_id = e.destination_id
                         JOIN category c ON c.category_id = e.category_id""",
        "search": ["e.name", "d.name", "e.venue"], "filter": {"destination_id": "e.destination_id"},
        "columns": ["event_id", "name", "destination", "start_date", "end_date", "ticket_price",
                    "total_tickets", "tickets_available"],
        "fields": [F("destination_id", "Destination", "ref", ref="destinations", required=True),
                   F("name", "Name", required=True), F("category_id", "Category", "ref", ref="categories", required=True),
                   F("description", "Description", "textarea"), F("venue", "Venue"),
                   F("start_date", "Start date", "date", required=True), F("end_date", "End date", "date", required=True),
                   F("start_time", "Start time", "time"),
                   F("ticket_price", "Ticket price (Rs.)", "number", min=0),
                   F("total_tickets", "Total tickets", "int", required=True, min=0),
                   F("tickets_available", "Tickets left (auto)", "int", readonly=True)],
    },
    "agencies": {
        "singular": "travel agency", "label": "Travel Agencies", "table": "travel_agency", "pk": "agency_id", "icon": "briefcase",
        "list_sql": """SELECT ta.*,
                              (SELECT COUNT(*) FROM agency_service s WHERE s.agency_id = ta.agency_id) AS destinations,
                              (SELECT GROUP_CONCAT(c.name) FROM agency_specialty sp JOIN category c
                                  ON c.category_id = sp.category_id WHERE sp.agency_id = ta.agency_id) AS specialties
                         FROM travel_agency ta""",
        "search": ["ta.name", "ta.email"],
        "columns": ["agency_id", "name", "email", "rating", "years_experience", "destinations", "specialties", "is_active"],
        "fields": [F("name", "Name", required=True), F("email", "Email", "email", required=True), F("phone", "Phone"),
                   F("rating", "Rating (0-5)", "number", min=0, max=5),
                   F("years_experience", "Years of experience", "int", min=0, max=100),
                   F("description", "Description", "textarea"), F("is_active", "Active", "bool")],
    },
    "agency_services": {
        "singular": "coverage entry", "label": "Agency Coverage", "table": "agency_service", "pk": ["agency_id", "destination_id"], "icon": "map",
        "list_sql": """SELECT s.*, CONCAT(s.agency_id, '-', s.destination_id) AS id, ta.name AS agency,
                              d.name AS destination
                         FROM agency_service s JOIN travel_agency ta ON ta.agency_id = s.agency_id
                         JOIN destination d ON d.destination_id = s.destination_id""",
        "search": ["ta.name", "d.name"], "filter": {"agency_id": "s.agency_id"},
        "columns": ["agency", "destination", "price_per_day", "min_days", "max_days"],
        "fields": [F("agency_id", "Agency", "ref", ref="agencies", required=True),
                   F("destination_id", "Destination", "ref", ref="destinations", required=True),
                   F("price_per_day", "Price / person / day (Rs.)", "number", required=True, min=1),
                   F("min_days", "Min days", "int", min=1, max=60), F("max_days", "Max days", "int", min=1, max=60)],
    },
    "agency_availability": {
        "singular": "availability window", "label": "Agency Availability", "table": "agency_availability", "pk": "availability_id", "icon": "calendar-check",
        "list_sql": """SELECT av.*, ta.name AS agency FROM agency_availability av
                         JOIN travel_agency ta ON ta.agency_id = av.agency_id""",
        "search": ["ta.name"], "filter": {"agency_id": "av.agency_id"},
        "columns": ["availability_id", "agency", "start_date", "end_date", "slots_available"],
        "fields": [F("agency_id", "Agency", "ref", ref="agencies", required=True),
                   F("start_date", "From", "date", required=True), F("end_date", "To", "date", required=True),
                   F("slots_available", "Free slots (groups)", "int", required=True, min=0, max=500)],
    },
}

# label column used for <select> dropdowns of foreign keys
OPTION_LABEL = {
    "categories": ("category_id", "name", "category"),
    "destinations": ("destination_id", "CONCAT(name, ' (', state, ')')", "destination"),
    "hotels": ("hotel_id", "name", "hotel"),
    "agencies": ("agency_id", "name", "travel_agency"),
    "users": ("user_id", "CONCAT(full_name, ' <', email, '>')", "users"),
}
