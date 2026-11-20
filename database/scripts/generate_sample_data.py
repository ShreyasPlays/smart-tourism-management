"""
Generates database/sample_data.sql  (deterministic: same output every run).

    python database/scripts/generate_sample_data.py

All dates are written RELATIVE to CURDATE() / NOW(), so the data always
looks "current" no matter when the database is installed: upcoming events
stay upcoming and the analytics charts always show the last 12 months.

Demo logins created:
    admin@smarttourism.com    / Admin@123
    tourist@smarttourism.com  / Tourist@123   (plus 14 more tourists, same password)
"""
import os
import random
from werkzeug.security import generate_password_hash

random.seed(42)
OUT = os.path.join(os.path.dirname(__file__), "..", "sample_data.sql")

CATEGORIES = [  # name, bootstrap icon
    ("Beach", "water"), ("Heritage", "bank"), ("Adventure", "lightning-charge"),
    ("Nature", "tree"), ("Spiritual", "brightness-high"), ("Wildlife", "binoculars"),
    ("Culture", "music-note-beamed"), ("Food", "egg-fried"), ("Nightlife", "moon-stars"),
    ("Shopping", "bag"), ("Wellness", "heart-pulse"),
]
CAT = {name: i + 1 for i, (name, _) in enumerate(CATEGORIES)}

# name, city, state, category, best time, daily cost pp, popularity, featured, description
DESTINATIONS = [
    ("Goa Beaches", "Panaji", "Goa", "Beach", "November - February", 2500, 95, True,
     "Golden beaches, Portuguese-era churches, seafood shacks and lively nightlife along India's west coast."),
    ("Jaipur - The Pink City", "Jaipur", "Rajasthan", "Heritage", "October - March", 2200, 90, True,
     "Royal forts, palaces and colourful bazaars in the capital of Rajasthan."),
    ("Manali", "Manali", "Himachal Pradesh", "Adventure", "March - June", 2000, 88, True,
     "Snow-capped Himalayan valleys, river rafting, paragliding and the gateway to Rohtang Pass."),
    ("Munnar Tea Hills", "Munnar", "Kerala", "Nature", "September - March", 1800, 80, True,
     "Rolling tea estates, misty hills, waterfalls and the endangered Nilgiri tahr."),
    ("Alleppey Backwaters", "Alappuzha", "Kerala", "Nature", "November - February", 2600, 84, False,
     "Houseboat cruises through palm-fringed canals, lagoons and village life."),
    ("Varanasi", "Varanasi", "Uttar Pradesh", "Spiritual", "October - March", 1500, 86, True,
     "One of the world's oldest living cities, famous for its ghats and the evening Ganga Aarti."),
    ("Rishikesh", "Rishikesh", "Uttarakhand", "Wellness", "September - April", 1600, 82, False,
     "Yoga capital of the world with white-water rafting on the Ganges and Himalayan foothills."),
    ("Udaipur - City of Lakes", "Udaipur", "Rajasthan", "Heritage", "September - March", 2700, 85, True,
     "Romantic lake palaces, sunset boat rides and Rajput architecture."),
    ("Agra", "Agra", "Uttar Pradesh", "Heritage", "October - March", 1900, 92, True,
     "Home of the Taj Mahal, Agra Fort and Mughal-era monuments."),
    ("Darjeeling", "Darjeeling", "West Bengal", "Nature", "March - May", 1700, 75, False,
     "Tea gardens, the toy train and sunrise views of Kanchenjunga."),
    ("Leh Ladakh", "Leh", "Ladakh", "Adventure", "June - September", 3000, 87, True,
     "High-altitude desert, Buddhist monasteries, Pangong Lake and epic road trips."),
    ("Havelock Island", "Port Blair", "Andaman and Nicobar", "Beach", "October - May", 3500, 78, False,
     "Turquoise water, coral reefs, scuba diving and Radhanagar beach."),
    ("Mysuru", "Mysuru", "Karnataka", "Culture", "October - February", 1600, 72, False,
     "Palaces, silk, sandalwood and the grand Dasara festival."),
    ("Hampi", "Hampi", "Karnataka", "Heritage", "October - February", 1300, 70, False,
     "Boulder landscapes and ruins of the Vijayanagara empire, a UNESCO World Heritage site."),
    ("Puducherry", "Puducherry", "Puducherry", "Culture", "October - March", 2000, 74, False,
     "French Quarter streets, cafes, Auroville and quiet beaches."),
    ("Shimla", "Shimla", "Himachal Pradesh", "Nature", "March - June", 1900, 76, False,
     "Colonial hill station with the Mall Road, Ridge and toy train."),
    ("Jim Corbett", "Ramnagar", "Uttarakhand", "Wildlife", "November - June", 2400, 73, False,
     "India's oldest national park, famous for Bengal tigers and jungle safaris."),
    ("Mumbai", "Mumbai", "Maharashtra", "Nightlife", "November - February", 3200, 89, False,
     "The city that never sleeps: Marine Drive, street food, Bollywood and nightlife."),
    ("Amritsar", "Amritsar", "Punjab", "Spiritual", "October - March", 1500, 83, False,
     "The Golden Temple, Wagah border ceremony and legendary Punjabi food."),
    ("Coorg", "Madikeri", "Karnataka", "Nature", "October - May", 2300, 71, False,
     "Coffee plantations, waterfalls and misty Western Ghats trails."),
]

# per destination: list of (name, category, fee, open, close, hours, popularity, description)
ATTRACTIONS = {
    1: [("Baga Beach", "Beach", 0, None, None, 3, 92, "Famous for water sports and beach shacks."),
        ("Basilica of Bom Jesus", "Heritage", 0, "09:00", "18:30", 1.5, 80, "UNESCO-listed 16th-century church."),
        ("Dudhsagar Falls", "Nature", 400, "08:00", "17:00", 5, 78, "Four-tiered waterfall on the Goa-Karnataka border."),
        ("Tito's Lane", "Nightlife", 0, "19:00", "23:59", 3, 85, "Goa's best-known nightlife street."),
        ("Anjuna Flea Market", "Shopping", 0, "09:00", "18:00", 2, 70, "Wednesday flea market for crafts and souvenirs.")],
    2: [("Amber Fort", "Heritage", 500, "08:00", "17:30", 3, 95, "Hilltop fort with mirror palace and elephant path."),
        ("Hawa Mahal", "Heritage", 200, "09:00", "17:00", 1, 90, "Palace of Winds with 953 windows."),
        ("City Palace Jaipur", "Culture", 700, "09:30", "17:00", 2, 82, "Royal residence and museum."),
        ("Johari Bazaar", "Shopping", 0, "10:00", "21:00", 2, 75, "Jewellery and textile market."),
        ("Chokhi Dhani", "Food", 900, "17:00", "23:00", 3, 78, "Rajasthani village-themed dinner and folk shows.")],
    3: [("Solang Valley", "Adventure", 0, "09:00", "18:00", 4, 90, "Paragliding, zorbing and skiing in winter."),
        ("Hadimba Temple", "Spiritual", 0, "08:00", "18:00", 1, 75, "Wooden temple amid cedar forest."),
        ("Beas River Rafting", "Adventure", 1200, "09:00", "16:00", 3, 85, "Grade II-III white water rafting."),
        ("Old Manali Cafes", "Food", 0, "10:00", "23:00", 2, 70, "Riverside cafes and bakeries.")],
    4: [("Eravikulam National Park", "Wildlife", 200, "07:30", "16:00", 3, 85, "Home of the Nilgiri tahr."),
        ("Tea Museum", "Culture", 125, "09:00", "17:00", 1.5, 70, "History of tea processing in Munnar."),
        ("Mattupetty Dam", "Nature", 50, "09:30", "17:30", 2, 72, "Lake with boating and elephant sightings."),
        ("Attukal Waterfalls", "Nature", 0, "08:00", "18:00", 1.5, 65, "Waterfall trek between hills.")],
    5: [("Houseboat Cruise", "Nature", 6000, "12:00", "17:00", 5, 95, "Overnight or day cruise on the backwaters."),
        ("Alleppey Beach", "Beach", 0, None, None, 2, 70, "Old pier and sunset views."),
        ("Ayurvedic Spa Retreat", "Wellness", 2500, "08:00", "20:00", 2, 68, "Traditional Kerala massage therapies.")],
    6: [("Dashashwamedh Ghat Aarti", "Spiritual", 0, "18:00", "20:00", 2, 98, "Spectacular evening Ganga Aarti."),
        ("Sunrise Boat Ride", "Spiritual", 300, "05:30", "08:00", 1.5, 88, "Row past the ghats at dawn."),
        ("Sarnath", "Heritage", 25, "07:00", "17:00", 3, 80, "Where Buddha gave his first sermon."),
        ("Kashi Vishwanath Temple", "Spiritual", 0, "04:00", "23:00", 2, 90, "Iconic Shiva temple."),
        ("Banarasi Street Food Walk", "Food", 600, "17:00", "21:00", 2.5, 76, "Kachori, chaat and lassi trail.")],
    7: [("Laxman Jhula", "Spiritual", 0, None, None, 1, 80, "Iconic suspension bridge over the Ganges."),
        ("River Rafting Shivpuri", "Adventure", 1000, "08:00", "16:00", 3, 92, "16 km rapids stretch."),
        ("Parmarth Niketan Yoga", "Wellness", 500, "06:00", "19:00", 2, 82, "Yoga classes and evening aarti."),
        ("Beatles Ashram", "Culture", 150, "09:00", "17:00", 1.5, 68, "Graffiti-covered ashram ruins.")],
    8: [("City Palace Udaipur", "Heritage", 300, "09:30", "17:30", 2.5, 92, "Largest palace complex in Rajasthan."),
        ("Lake Pichola Boat Ride", "Nature", 400, "10:00", "18:00", 1, 90, "Sunset cruise past Jag Mandir."),
        ("Bagore Ki Haveli Dance Show", "Culture", 150, "19:00", "20:00", 1, 75, "Rajasthani folk dance evening."),
        ("Sajjangarh Monsoon Palace", "Heritage", 100, "09:00", "18:00", 1.5, 70, "Hilltop palace with sunset views.")],
    9: [("Taj Mahal", "Heritage", 1100, "06:00", "18:30", 3, 100, "Wonder of the world in white marble."),
        ("Agra Fort", "Heritage", 650, "06:00", "18:00", 2, 85, "Red sandstone Mughal fortress."),
        ("Mehtab Bagh", "Nature", 300, "06:00", "18:00", 1, 70, "Garden with sunset view of the Taj."),
        ("Fatehpur Sikri", "Heritage", 610, "06:00", "18:00", 3, 78, "Abandoned Mughal capital.")],
    10: [("Tiger Hill Sunrise", "Nature", 50, "04:00", "07:00", 2, 90, "Sunrise over Kanchenjunga."),
         ("Darjeeling Himalayan Railway", "Heritage", 1500, "09:00", "16:00", 2, 85, "UNESCO toy train joy ride."),
         ("Happy Valley Tea Estate", "Food", 100, "08:00", "16:00", 1.5, 72, "Tea tasting and factory tour.")],
    11: [("Pangong Lake", "Nature", 0, None, None, 6, 95, "Colour-changing high-altitude lake."),
         ("Khardung La Pass", "Adventure", 0, None, None, 4, 88, "One of the highest motorable passes."),
         ("Thiksey Monastery", "Spiritual", 50, "06:00", "18:00", 2, 80, "Twelve-storey Buddhist monastery."),
         ("Nubra Valley Camel Safari", "Adventure", 800, "08:00", "17:00", 3, 76, "Double-humped Bactrian camels.")],
    12: [("Radhanagar Beach", "Beach", 0, None, None, 3, 95, "Rated among Asia's best beaches."),
         ("Scuba Diving Havelock", "Adventure", 4500, "07:00", "16:00", 3, 90, "Beginner dives over coral reefs."),
         ("Elephant Beach Snorkelling", "Beach", 1500, "08:00", "15:00", 3, 78, "Shallow reefs and glass-bottom boats.")],
    13: [("Mysore Palace", "Heritage", 120, "10:00", "17:30", 2, 95, "Indo-Saracenic palace lit by 97,000 bulbs."),
         ("Chamundi Hills", "Spiritual", 0, "07:30", "21:00", 2, 75, "Temple on a hill above the city."),
         ("Devaraja Market", "Shopping", 0, "07:00", "20:00", 1.5, 65, "Flowers, spices and sandalwood.")],
    14: [("Virupaksha Temple", "Spiritual", 0, "06:00", "18:00", 1.5, 85, "Living temple since the 7th century."),
         ("Vittala Temple Stone Chariot", "Heritage", 600, "08:30", "17:30", 2, 92, "Musical pillars and iconic stone chariot."),
         ("Hampi Bouldering", "Adventure", 800, "06:00", "11:00", 3, 60, "World-class granite boulder climbing.")],
    15: [("Promenade Beach", "Beach", 0, None, None, 1.5, 78, "Seaside walk in the French Quarter."),
         ("Auroville Matrimandir", "Wellness", 0, "09:00", "16:00", 2.5, 82, "Golden meditation sphere."),
         ("French Quarter Heritage Walk", "Culture", 400, "07:00", "10:00", 2, 75, "Colonial villas and cafes.")],
    16: [("The Ridge and Mall Road", "Shopping", 0, None, None, 2, 88, "Shimla's colonial heart."),
         ("Kufri", "Adventure", 300, "09:00", "17:00", 3, 75, "Snow activities and horse rides."),
         ("Jakhoo Temple", "Spiritual", 0, "07:00", "20:00", 1.5, 70, "Hanuman temple on Shimla's highest peak.")],
    17: [("Jeep Safari Dhikala", "Wildlife", 4500, "06:00", "18:00", 4, 95, "Best zone for tiger sightings."),
         ("Corbett Museum", "Culture", 50, "08:00", "17:00", 1, 60, "Home of hunter-turned-conservationist Jim Corbett."),
         ("Garjiya Devi Temple", "Spiritual", 0, "06:00", "19:00", 1, 62, "Temple on a rock in the Kosi river.")],
    18: [("Gateway of India", "Heritage", 0, None, None, 1, 92, "Iconic arch on the harbour."),
         ("Marine Drive", "Nature", 0, None, None, 1.5, 88, "The Queen's Necklace at night."),
         ("Elephanta Caves", "Heritage", 600, "09:00", "17:00", 4, 75, "Rock-cut Shiva cave temples."),
         ("Bandra Night Out", "Nightlife", 0, "20:00", "23:59", 3, 80, "Bars, cafes and live music."),
         ("Colaba Causeway", "Shopping", 0, "10:00", "22:00", 2, 76, "Street shopping strip.")],
    19: [("Golden Temple", "Spiritual", 0, "02:30", "22:00", 3, 100, "Harmandir Sahib and the community kitchen."),
         ("Wagah Border Ceremony", "Culture", 0, "15:30", "18:00", 3, 90, "Beating Retreat ceremony."),
         ("Jallianwala Bagh", "Heritage", 0, "06:30", "19:30", 1, 82, "Memorial garden."),
         ("Amritsari Kulcha Trail", "Food", 500, "08:00", "22:00", 2, 74, "Kulcha, lassi and pinni.")],
    20: [("Abbey Falls", "Nature", 50, "09:00", "17:00", 1.5, 78, "Waterfall amid coffee estates."),
         ("Dubare Elephant Camp", "Wildlife", 1000, "08:30", "17:00", 3, 74, "Bathe and feed elephants."),
         ("Coffee Plantation Tour", "Food", 600, "09:00", "16:00", 2, 70, "Bean-to-cup estate walk."),
         ("Namdroling Golden Temple", "Spiritual", 0, "07:00", "20:00", 1.5, 72, "Tibetan monastery.")],
}

HOTEL_NAMES = [("Residency", 3), ("Grand Palace", 5), ("Comfort Inn", 3), ("Heritage Haveli", 4),
               ("Backpackers Hostel", 2), ("Lake View Resort", 4)]
RESTAURANT_CUISINES = {
    "Goa": ["Goan Seafood", "Portuguese"], "Rajasthan": ["Rajasthani Thali", "North Indian"],
    "Himachal Pradesh": ["Himachali", "Cafe & Bakery"], "Kerala": ["Kerala Sadya", "Seafood"],
    "Uttar Pradesh": ["Mughlai", "Street Food"], "Uttarakhand": ["Garhwali", "Cafe & Bakery"],
    "West Bengal": ["Tibetan", "Bengali"], "Ladakh": ["Tibetan", "Cafe & Bakery"],
    "Andaman and Nicobar": ["Seafood", "Continental"], "Karnataka": ["South Indian", "Coorgi"],
    "Puducherry": ["French", "Tamil"], "Maharashtra": ["Street Food", "Coastal"],
    "Punjab": ["Punjabi Dhaba", "North Indian"],
}
REST_PREFIX = ["Spice Route", "The Local Table", "Saffron", "Blue Lagoon", "Royal Rasoi", "Little Cafe",
               "Masala Junction", "Green Leaf", "Ocean Bites", "Mountain Kitchen"]

# name, destination, category, days-from-today start, duration, price, tickets, venue, time
EVENTS = [
    ("Sunburn Goa Music Festival", 1, "Nightlife", 25, 3, 3500, 500, "Vagator Beach", "16:00"),
    ("Goa Carnival", 1, "Culture", 80, 4, 0, 2000, "Panaji streets", "15:00"),
    ("Jaipur Literature Festival", 2, "Culture", 60, 5, 500, 800, "Hotel Clarks Amer", "10:00"),
    ("Rajasthan Kite Festival", 2, "Culture", 10, 1, 200, 300, "Jal Mahal grounds", "09:00"),
    ("Manali Winter Carnival", 3, "Culture", 40, 5, 300, 600, "Mall Road Manali", "11:00"),
    ("Solang Snow Skiing Camp", 3, "Adventure", 15, 3, 4000, 40, "Solang Valley", "08:00"),
    ("Munnar Flower Show", 4, "Nature", 35, 7, 100, 1000, "Munnar Botanical Garden", "09:00"),
    ("Nehru Trophy Boat Race", 5, "Culture", 120, 1, 1000, 1500, "Punnamada Lake", "11:00"),
    ("Dev Deepawali", 6, "Spiritual", 5, 1, 0, 3000, "Ganga Ghats", "17:30"),
    ("Varanasi Classical Music Night", 6, "Culture", 18, 1, 600, 200, "Assi Ghat", "19:00"),
    ("International Yoga Festival", 7, "Wellness", 100, 7, 2500, 400, "Parmarth Niketan", "06:00"),
    ("Rishikesh Rafting Championship", 7, "Adventure", 45, 2, 800, 150, "Shivpuri", "09:00"),
    ("Udaipur World Music Festival", 8, "Culture", 70, 3, 1200, 700, "Fateh Sagar Lake", "17:00"),
    ("Taj Mahotsav", 9, "Culture", 90, 10, 50, 5000, "Shilpgram, Agra", "10:00"),
    ("Taj Moonlight Viewing", 9, "Heritage", 12, 1, 1100, 2, "Taj Mahal", "20:30"),   # only 2 tickets -> concurrency demo
    ("Darjeeling Tea Festival", 10, "Food", 30, 3, 300, 400, "Chowrasta Mall", "10:00"),
    ("Hemis Festival", 11, "Spiritual", 150, 2, 0, 1000, "Hemis Monastery", "08:00"),
    ("Ladakh Marathon", 11, "Adventure", 160, 1, 2000, 300, "Leh Polo Ground", "06:00"),
    ("Andaman Island Tourism Festival", 12, "Culture", 55, 5, 100, 800, "Netaji Stadium", "16:00"),
    ("Mysuru Dasara", 13, "Culture", 130, 10, 300, 5000, "Mysore Palace", "18:00"),
    ("Hampi Utsav", 14, "Culture", 75, 3, 0, 2000, "Hampi ruins", "17:00"),
    ("Puducherry Food Festival", 15, "Food", 22, 2, 250, 500, "Promenade Beach", "12:00"),
    ("Shimla Ice Skating Carnival", 16, "Adventure", 50, 2, 400, 200, "Shimla Ice Rink", "07:00"),
    ("Corbett Bird Watching Week", 17, "Wildlife", 28, 5, 1500, 60, "Corbett National Park", "06:30"),
    ("Kala Ghoda Arts Festival", 18, "Culture", 65, 9, 0, 3000, "Kala Ghoda, Fort", "10:00"),
    ("Mumbai Comedy Night", 18, "Nightlife", 8, 1, 999, 250, "NCPA Mumbai", "20:00"),
    ("Baisakhi Celebrations", 19, "Culture", 140, 2, 0, 3000, "Golden Temple complex", "08:00"),
    ("Coorg Coffee Festival", 20, "Food", 33, 2, 200, 400, "Madikeri Fort grounds", "10:00"),
    ("Holi Colour Fest (past)", 2, "Culture", -40, 1, 500, 300, "Jaipur Polo Ground", "10:00"),
]

# name, rating, years, specialities, description
AGENCIES = [
    ("Himalayan Trails", 4.7, 15, ["Adventure", "Nature", "Spiritual"], "Specialists in Himalayan treks and road trips."),
    ("Royal Rajasthan Tours", 4.5, 20, ["Heritage", "Culture", "Shopping"], "Palace and fort tours across Rajasthan."),
    ("Coastal Escapes", 4.2, 8, ["Beach", "Nightlife", "Food"], "Beach holidays in Goa, Andaman and Kerala."),
    ("Kerala Green Holidays", 4.6, 12, ["Nature", "Wellness", "Wildlife"], "Backwater cruises and Ayurveda retreats."),
    ("Budget Yatra", 3.9, 5, ["Heritage", "Spiritual", "Food"], "Affordable group tours for students and families."),
    ("Spiritual India Journeys", 4.4, 18, ["Spiritual", "Wellness", "Culture"], "Pilgrimage and yoga tours."),
    ("Wild Safari Co.", 4.3, 10, ["Wildlife", "Nature", "Adventure"], "Jungle safaris with naturalist guides."),
    ("Incredible India Holidays", 4.8, 25, ["Heritage", "Culture", "Nature", "Beach"], "Premium pan-India packages."),
    ("Weekend Wanderers", 4.0, 3, ["Adventure", "Nightlife", "Food"], "Short weekend getaways for young travellers."),
    ("Southern Splendour", 4.1, 9, ["Heritage", "Culture", "Nature"], "Karnataka and Tamil Nadu circuits."),
    ("Closed Travels Ltd", 4.9, 30, ["Heritage"], "Inactive agency - used to show eligibility rules."),
]
# agency -> list of (destination, price_per_day, min_days, max_days)
AGENCY_SERVICES = {
    1: [(3, 2200, 3, 10), (11, 3200, 5, 12), (7, 1500, 2, 7), (16, 1800, 2, 6), (10, 1700, 2, 6)],
    2: [(2, 2000, 2, 6), (8, 2400, 2, 5), (9, 1800, 1, 4)],
    3: [(1, 2600, 3, 8), (12, 3800, 4, 9), (5, 2700, 2, 5), (18, 3000, 2, 5)],
    4: [(4, 1900, 2, 6), (5, 2500, 2, 5), (20, 2100, 2, 5)],
    5: [(2, 1100, 2, 5), (9, 1000, 1, 3), (6, 900, 2, 4), (19, 950, 2, 4), (14, 900, 2, 4)],
    6: [(6, 1600, 2, 6), (7, 1700, 3, 10), (19, 1500, 2, 5)],
    7: [(17, 3200, 2, 5), (4, 2300, 2, 4), (20, 2000, 2, 4)],
    8: [(2, 3500, 2, 7), (9, 3200, 1, 5), (8, 3800, 2, 6), (1, 4200, 3, 8), (4, 3300, 3, 7), (13, 2900, 2, 5)],
    9: [(1, 1800, 2, 4), (3, 1600, 2, 4), (18, 2000, 1, 3), (7, 1200, 2, 3)],
    10: [(13, 1500, 2, 5), (14, 1400, 2, 4), (15, 1700, 2, 5), (20, 1600, 2, 5)],
    11: [(2, 1000, 1, 10), (9, 1000, 1, 10)],
}

FIRST = ["Aarav", "Priya", "Rohan", "Ananya", "Vikram", "Sneha", "Arjun", "Kavya", "Rahul", "Meera",
         "Karan", "Isha", "Aditya", "Neha", "Siddharth"]
LAST = ["Sharma", "Iyer", "Patel", "Reddy", "Singh", "Nair", "Gupta", "Menon", "Verma", "Das",
        "Kapoor", "Joshi", "Rao", "Kulkarni", "Bose"]
CITIES = ["Mumbai", "Bengaluru", "Delhi", "Chennai", "Hyderabad", "Pune", "Kolkata", "Ahmedabad"]
# year of birth spread so every age group appears
BIRTH_YEARS = [1998, 2001, 1990, 2004, 1975, 1996, 1985, 2009, 1960, 1993, 1970, 2002, 1988, 1955, 1999]

REVIEW_TEXT = {
    5: [("Absolutely loved it", "One of the best experiences of my life. Highly recommended!"),
        ("Must visit", "Everything was perfect - clean, well organised and beautiful."),
        ("Outstanding", "Exceeded every expectation. Will definitely come back.")],
    4: [("Very good", "Great experience overall, a little crowded on weekends."),
        ("Worth it", "Really enjoyed it. Go early in the morning to avoid queues."),
        ("Lovely place", "Beautiful and well maintained, slightly pricey.")],
    3: [("Decent", "Good but not as amazing as people say."),
        ("Average experience", "Okay for a short visit. Facilities could be better.")],
    2: [("Disappointing", "Overcrowded and poorly managed when we visited.")],
    1: [("Not recommended", "Very poor experience, would not go again.")],
}


def q(v):
    """SQL literal."""
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str) and v.startswith("@@"):      # raw SQL expression marker
        return v[2:]
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def d(days):
    return f"@@DATE_ADD(CURDATE(), INTERVAL {days} DAY)"


def dt(days, hour=10):
    return f"@@DATE_ADD(DATE_ADD(CURDATE(), INTERVAL {days} DAY), INTERVAL {hour} HOUR)"


def insert(table, cols, rows):
    out = [f"INSERT INTO {table} ({', '.join(cols)}) VALUES"]
    out.append(",\n".join("  (" + ", ".join(q(v) for v in r) + ")" for r in rows) + ";\n")
    return "\n".join(out)


def rating_choice():
    return random.choices([5, 4, 3, 2, 1], weights=[40, 35, 15, 6, 4])[0]


def main():
    sql = ["-- =====================================================================",
           "--  sample_data.sql  ::  GENERATED by database/scripts/generate_sample_data.py",
           "--  Do not edit by hand - change the generator and re-run it.",
           "--  Dates are relative to CURDATE() so the data always looks current.",
           "-- =====================================================================",
           "USE smart_tourism;", "SET FOREIGN_KEY_CHECKS = 1;", ""]

    sql.append(insert("category", ["name", "icon"], CATEGORIES))

    # ---------------- users ----------------
    admin_hash = generate_password_hash("Admin@123", method="pbkdf2:sha256")
    tourist_hash = generate_password_hash("Tourist@123", method="pbkdf2:sha256")
    users = [("System Administrator", "admin@smarttourism.com", admin_hash, "9000000000",
              "1985-05-15", "Male", "Bengaluru", "ADMIN", dt(-365))]
    for i in range(15):
        email = "tourist@smarttourism.com" if i == 0 else f"{FIRST[i].lower()}.{LAST[i].lower()}@example.com"
        users.append((f"{FIRST[i]} {LAST[i]}", email, tourist_hash, f"98{random.randint(10000000, 99999999)}",
                      f"{BIRTH_YEARS[i]}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
                      "Female" if i % 2 else "Male", random.choice(CITIES), "TOURIST", dt(-random.randint(30, 360))))
    sql.append(insert("users", ["full_name", "email", "password_hash", "phone", "date_of_birth", "gender",
                                "city", "role", "created_at"], users))
    tourist_ids = list(range(2, 17))
    interests = []
    for uid in tourist_ids:
        for c in random.sample(range(1, len(CATEGORIES) + 1), random.randint(2, 4)):
            interests.append((uid, c))
    sql.append(insert("user_interest", ["user_id", "category_id"], interests))

    # ---------------- destinations & attractions ----------------
    sql.append(insert("destination", ["name", "city", "state", "category_id", "best_time_to_visit",
                                      "avg_daily_cost", "popularity_score", "is_featured", "description"],
                      [(n, c, s, CAT[cat], b, cost, pop, f, desc)
                       for n, c, s, cat, b, cost, pop, f, desc in DESTINATIONS]))
    attr_rows, attr_dest = [], []
    for dest_id, items in ATTRACTIONS.items():
        for name, cat, fee, op, cl, hrs, pop, desc in items:
            attr_rows.append((dest_id, name, CAT[cat], desc, fee, op, cl, hrs, pop))
            attr_dest.append(dest_id)
    sql.append(insert("attraction", ["destination_id", "name", "category_id", "description", "entry_fee",
                                     "opening_time", "closing_time", "visit_hours", "popularity_score"], attr_rows))

    # ---------------- hotels & rooms ----------------
    hotels, rooms = [], []
    hotel_dest = []
    for dest_id, (dname, city, state, *_rest) in enumerate(DESTINATIONS, start=1):
        cost = DESTINATIONS[dest_id - 1][5]
        for hn, stars in random.sample(HOTEL_NAMES, 3 if dest_id <= 6 else 2):
            hotels.append((dest_id, f"{city} {hn}", f"{random.randint(1, 200)} Main Road, {city}", stars,
                           f"A {stars}-star stay in {city} with friendly service and easy access to major sights.",
                           f"0{random.randint(100, 999)}{random.randint(1000000, 9999999)}"))
            hotel_dest.append(dest_id)
            hid = len(hotels)
            base = int(cost * (0.35 + stars * 0.35)) // 100 * 100
            types = [("Standard", 1.0, 2), ("Deluxe", 1.5, 2), ("Suite", 2.6, 3), ("Family", 1.9, 4)]
            for rtype, mult, cap in (types if stars >= 4 else types[:2] + [types[3]]):
                total = random.randint(4, 15)
                rooms.append((hid, rtype, base * mult // 50 * 50, cap, total, total))
    # one deliberately scarce room for the concurrency demo: hotel 1 Suite -> 1 room
    sql.append(insert("hotel", ["destination_id", "name", "address", "star_rating", "description", "phone"], hotels))
    sql.append(insert("hotel_room", ["hotel_id", "room_type", "price_per_night", "capacity",
                                     "total_rooms", "available_rooms"], rooms))
    sql.append("-- Concurrency demo: make one room type have exactly ONE room left\n"
               "UPDATE hotel_room SET total_rooms = 1, available_rooms = 1 WHERE room_id = 1;\n")

    # ---------------- restaurants ----------------
    rests = []
    for dest_id, (dname, city, state, *_r) in enumerate(DESTINATIONS, start=1):
        for k, cuisine in enumerate(RESTAURANT_CUISINES[state]):
            pr = random.choice(["Budget", "Mid-range", "Premium"])
            cost2 = {"Budget": random.randint(4, 8) * 100, "Mid-range": random.randint(10, 18) * 100,
                     "Premium": random.randint(25, 45) * 100}[pr]
            rests.append((dest_id, f"{REST_PREFIX[(dest_id + k * 3) % len(REST_PREFIX)]} {city}", cuisine, pr, cost2,
                          cuisine in ("Rajasthani Thali", "Kerala Sadya", "South Indian", "Garhwali"),
                          f"{random.randint(1, 99)} Market Street, {city}",
                          random.choice(["07:00", "11:00", "12:00"]), random.choice(["22:00", "23:00", "23:30"])))
    sql.append(insert("restaurant", ["destination_id", "name", "cuisine", "price_range", "avg_cost_for_two",
                                     "is_pure_veg", "address", "opening_time", "closing_time"], rests))

    # ---------------- events ----------------
    ev_rows = []
    for name, dest, cat, start, dur, price, tickets, venue, tm in EVENTS:
        ev_rows.append((dest, name, CAT[cat], f"{name} - one of the highlights of the season.", venue,
                        d(start), d(start + dur - 1), tm, price, tickets, tickets))
    sql.append(insert("event", ["destination_id", "name", "category_id", "description", "venue", "start_date",
                                "end_date", "start_time", "ticket_price", "total_tickets", "tickets_available"], ev_rows))

    # ---------------- agencies ----------------
    ag_rows = [(n, n.lower().replace(" ", "").replace(".", "") + "@agency.in", f"98{random.randint(10000000, 99999999)}",
                r, y, desc, n != "Closed Travels Ltd") for n, r, y, _s, desc in AGENCIES]
    sql.append(insert("travel_agency", ["name", "email", "phone", "rating", "years_experience",
                                        "description", "is_active"], ag_rows))
    spec = [(i, CAT[c]) for i, (_n, _r, _y, cats, _d) in enumerate(AGENCIES, start=1) for c in cats]
    sql.append(insert("agency_specialty", ["agency_id", "category_id"], spec))
    serv = [(a, de, p, mn, mx) for a, lst in AGENCY_SERVICES.items() for de, p, mn, mx in lst]
    sql.append(insert("agency_service", ["agency_id", "destination_id", "price_per_day", "min_days", "max_days"], serv))
    avail = []
    for a in AGENCY_SERVICES:
        # three windows over the next ~200 days with small gaps; some windows are full (0 slots)
        start = random.randint(0, 5)
        for w in range(3):
            length = random.randint(45, 70)
            slots = 0 if (a in (3, 9) and w == 0) else random.randint(1, 8)
            avail.append((a, d(start), d(start + length), slots))
            start += length + random.randint(3, 10)
    sql.append(insert("agency_availability", ["agency_id", "start_date", "end_date", "slots_available"], avail))

    # ---------------- trips (past + upcoming) ----------------
    trips, itins, items = [], [], []
    for t in range(30):
        uid = tourist_ids[t % len(tourist_ids)]
        dest = random.randint(1, len(DESTINATIONS))
        past = t < 22
        start = -random.randint(20, 330) if past else random.randint(15, 90)
        days = random.randint(2, 5)
        travelers = random.randint(1, 4)
        budget = (DESTINATIONS[dest - 1][5] * days * travelers * random.uniform(1.6, 2.6)) // 1000 * 1000
        ag = random.choice([None] + [a for a, lst in AGENCY_SERVICES.items() if any(s[0] == dest for s in lst)])
        trips.append((uid, dest, ag, f"{DESTINATIONS[dest - 1][1]} {'getaway' if days < 4 else 'holiday'}",
                      d(start), d(start + days - 1), budget, travelers, "COMPLETED" if past else "PLANNED",
                      dt(start - random.randint(10, 40))))
        tid = len(trips)
        dest_attrs = [i + 1 for i, de in enumerate(attr_dest) if de == dest]
        random.shuffle(dest_attrs)
        for day in range(1, days + 1):
            itins.append((tid, day, f"Day {day}"))
            iid = len(itins)
            if dest_attrs:
                a_id = dest_attrs.pop()
                fee = attr_rows[a_id - 1][4]
                items.append((iid, "ATTRACTION", a_id, None, None, None, "10:00", fee))
            if day == 1:
                items.append((iid, "CUSTOM", None, None, None, "Check-in and explore local market", "16:00", 0))
    sql.append(insert("trip", ["user_id", "destination_id", "agency_id", "title", "start_date", "end_date",
                               "budget", "travelers", "status", "created_at"], trips))
    sql.append(insert("itinerary", ["trip_id", "day_number", "title"], itins))
    sql.append(insert("itinerary_item", ["itinerary_id", "item_type", "attraction_id", "event_id", "restaurant_id",
                                         "custom_title", "start_time", "estimated_cost"], items))

    # ---------------- hotel bookings + payments (12 months of history) ----------------
    hb_rows, pay_rows, txn_rows = [], [], []
    for b in range(140):
        uid = random.choice(tourist_ids)
        room_idx = random.randrange(len(rooms))
        room_id = room_idx + 1
        if room_id == 1:
            continue
        price = rooms[room_idx][2]
        nights = random.randint(1, 5)
        n_rooms = 1 if random.random() < 0.8 else 2
        booked_ago = random.randint(1, 360)
        upcoming = b % 7 == 0
        if upcoming:
            check_in = random.randint(5, 60)
            status = "CONFIRMED"
        else:
            check_in = -booked_ago + random.randint(3, 25)
            if check_in > -1:
                check_in = -1 - nights
            status = "CANCELLED" if random.random() < 0.1 else "COMPLETED"
        booked = -booked_ago if not upcoming else -random.randint(1, 20)
        amount = price * nights * n_rooms
        hb_rows.append((uid, room_id, d(check_in), d(check_in + nights), n_rooms, n_rooms * 2 - random.randint(0, 1),
                        amount, status, dt(booked, random.randint(8, 22)),
                        dt(booked + 1) if status == "CANCELLED" else None))
        bid = len(hb_rows)
        method = random.choice(["UPI", "UPI", "CARD", "NETBANKING", "WALLET"])
        if status == "CANCELLED":
            pstat = "REFUNDED"
        elif upcoming and random.random() < 0.4:
            pstat = "PENDING"
        else:
            pstat = "SUCCESSFUL"
        pay_rows.append((uid, bid, None, amount, None if pstat == "PENDING" else method, pstat,
                         None if pstat == "PENDING" else f"TXNSEEDH{bid:05d}",
                         dt(booked, 9), None if pstat == "PENDING" else dt(booked, 10)))
        pid = len(pay_rows)
        if pstat != "PENDING":
            txn_rows.append((pid, 1, method, "SUCCESSFUL", "Payment approved (simulated)", dt(booked, 10)))
        if pstat == "REFUNDED":
            txn_rows.append((pid, 2, method, "REFUNDED", "Full refund on cancellation", dt(booked + 1)))
    sql.append(insert("hotel_booking", ["user_id", "room_id", "check_in", "check_out", "rooms_booked", "guests",
                                        "total_amount", "status", "booked_at", "cancelled_at"], hb_rows))

    eb_rows = []
    for b in range(45):
        uid = random.choice(tourist_ids)
        ev_idx = random.randrange(len(EVENTS))
        name, dest, cat, start, dur, price, tickets, venue, tm = EVENTS[ev_idx]
        if tickets < 10:
            continue
        n = random.randint(1, 4)
        past = start < 0
        booked = start - random.randint(5, 30) if past else -random.randint(1, 30)
        status = "COMPLETED" if past else ("CANCELLED" if random.random() < 0.1 else "CONFIRMED")
        eb_rows.append((uid, ev_idx + 1, n, price * n, status, dt(booked, random.randint(8, 22)),
                        dt(booked + 1) if status == "CANCELLED" else None))
        bid = len(eb_rows)
        method = random.choice(["UPI", "CARD", "WALLET"])
        pstat = "REFUNDED" if status == "CANCELLED" else "SUCCESSFUL"
        pay_rows.append((uid, None, bid, price * n, method, pstat, f"TXNSEEDE{bid:05d}", dt(booked, 9), dt(booked, 10)))
        pid = len(pay_rows)
        txn_rows.append((pid, 1, method, "SUCCESSFUL", "Payment approved (simulated)", dt(booked, 10)))
        if pstat == "REFUNDED":
            txn_rows.append((pid, 2, method, "REFUNDED", "Full refund on cancellation", dt(booked + 1)))
    sql.append(insert("event_booking", ["user_id", "event_id", "tickets", "total_amount", "status",
                                        "booked_at", "cancelled_at"], eb_rows))
    sql.append(insert("payment", ["user_id", "hotel_booking_id", "event_booking_id", "amount", "method", "status",
                                  "transaction_ref", "created_at", "paid_at"], pay_rows))
    sql.append(insert("payment_transaction", ["payment_id", "attempt_no", "method", "outcome", "message",
                                              "created_at"], txn_rows))

    # ---------------- reviews (trigger updates avg ratings) ----------------
    rev_rows, seen = [], set()
    targets = ([("destination_id", i) for i in range(1, len(DESTINATIONS) + 1)] * 4
               + [("attraction_id", i) for i in range(1, len(attr_rows) + 1)] * 2
               + [("hotel_id", i) for i in range(1, len(hotels) + 1)] * 2
               + [("restaurant_id", i) for i in range(1, len(rests) + 1)])
    for col, tid in targets:
        uid = random.choice(tourist_ids)
        if (uid, col, tid) in seen:
            continue
        seen.add((uid, col, tid))
        r = rating_choice()
        title, text = random.choice(REVIEW_TEXT[r])
        rev_rows.append((uid, tid if col == "destination_id" else None, tid if col == "attraction_id" else None,
                         tid if col == "hotel_id" else None, tid if col == "restaurant_id" else None,
                         r, title, text, dt(-random.randint(1, 360))))
    sql.append("-- Each review INSERT fires trg_review_after_insert, which recalculates avg_rating.")
    sql.append(insert("review", ["user_id", "destination_id", "attraction_id", "hotel_id", "restaurant_id",
                                 "rating", "title", "comment", "created_at"], rev_rows))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(sql))
    print(f"Wrote {OUT}: {len(users)} users, {len(DESTINATIONS)} destinations, {len(attr_rows)} attractions, "
          f"{len(hotels)} hotels, {len(rooms)} room types, {len(rests)} restaurants, {len(EVENTS)} events, "
          f"{len(AGENCIES)} agencies, {len(trips)} trips, {len(hb_rows)} hotel bookings, "
          f"{len(eb_rows)} event bookings, {len(pay_rows)} payments, {len(rev_rows)} reviews")


if __name__ == "__main__":
    main()
