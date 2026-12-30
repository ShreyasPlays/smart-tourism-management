"""Static trust-profile metadata for the sample travel agencies in MySQL.

NOTE: The 10 agencies seeded in sample_data.sql are demo/sample records rather
than verified real-world Google Places entries. These static profiles supply
practical, trust-focused details travelers look for (support hours, response
time, languages, cancellation policy, inclusions, operating hub, safety checks)
without fabricating real-world Google reviews or government license numbers.
"""

from urllib.parse import quote_plus

DEFAULT_TRUST_PROFILE = {
    "hub_city": "India",
    "service_area": "Regional & domestic circuits",
    "response_time": "Under 4 hours",
    "support_hours": "9 AM to 9 PM IST (24/7 during active trips)",
    "group_size": "2 to 15 travelers",
    "languages": ["English", "Hindi"],
    "cancellation_policy": "Free cancellation up to 7 days before departure. 50% refund between 3 and 6 days.",
    "inclusions": [
        "Private or shared local transport as per package",
        "Experienced local trip coordinator / guide",
        "Pre-planned day-wise itinerary support",
        "Transparent day-wise per-person pricing",
    ],
    "trust_highlights": [
        "No hidden platform booking markup",
        "Clear day-wise itinerary & upfront pricing",
        "Dedicated support contact shared on confirmation",
        "Flexible rescheduling subject to slot availability",
    ],
    "sample_profile": True,
    "verification_note": "Sample partner profile. Check live reviews and agencies on Google Maps before real-world booking.",
}

AGENCY_TRUST_PROFILES = {
    "Himalayan Trails": {
        "hub_city": "Manali, Himachal Pradesh",
        "service_area": "Ladakh, Himachal Pradesh & Uttarakhand",
        "response_time": "Under 2 hours",
        "support_hours": "24/7 mountain trip helpline",
        "group_size": "2 to 12 trekkers",
        "languages": ["English", "Hindi", "Pahadi"],
        "cancellation_policy": "Free cancellation up to 10 days before departure. Full credit for weather-related road closures.",
        "inclusions": [
            "Acclimatization-friendly itinerary planning",
            "High-altitude experienced driver & local trek leader",
            "Basic first-aid and oxygen cylinder on road trips",
            "Permit assistance for restricted mountain zones",
        ],
        "trust_highlights": [
            "Safety-first altitude & weather monitoring",
            "Small group sizes for safer mountain travel",
            "Local drivers trained on Himalayan terrain",
            "Clear backup plan for landslides or snowfall",
        ],
    },
    "Royal Rajasthan Tours": {
        "hub_city": "Jaipur, Rajasthan",
        "service_area": "Jaipur, Udaipur, Jodhpur & Jaisalmer",
        "response_time": "Under 2 hours",
        "support_hours": "7 AM to 11 PM IST (24/7 on-trip desk)",
        "group_size": "2 to 18 travelers",
        "languages": ["English", "Hindi", "Rajasthani"],
        "cancellation_policy": "Free cancellation up to 7 days before departure. 50% refund between 3 and 6 days.",
        "inclusions": [
            "Air-conditioned chauffeur-driven vehicle",
            "Heritage fort & palace licensed guide coordination",
            "Curated cultural evening & local craft stops",
            "Hotel pickup and airport/station transfers",
        ],
        "trust_highlights": [
            "Two decades of Rajasthan heritage circuit experience",
            "Transparent monument entry & guide fee guidance",
            "Vetted heritage stays and desert camp partners",
            "Zero forced-shopping stop commitment",
        ],
    },
    "Coastal Escapes": {
        "hub_city": "Panaji, Goa",
        "service_area": "Goa, Kerala Coast & Island Getaways",
        "response_time": "Under 3 hours",
        "support_hours": "8 AM to 10 PM IST (24/7 on-trip WhatsApp)",
        "group_size": "2 to 16 travelers",
        "languages": ["English", "Hindi", "Konkani", "Marathi"],
        "cancellation_policy": "Free cancellation up to 7 days prior. Sea-activity rescheduling provided during rough weather.",
        "inclusions": [
            "Airport/railway station pickup and drop",
            "Vetted water-sports & boat cruise partners",
            "Beach-side stay and local café recommendations",
            "Entry permit guidance for protected island areas",
        ],
        "trust_highlights": [
            "Life-jacket & weather checks on all water activities",
            "No surprise peak-season surcharge after booking",
            "Local coastal coordinators on ground",
            "Family-friendly and couple-friendly route options",
        ],
    },
    "Kerala Green Holidays": {
        "hub_city": "Kochi, Kerala",
        "service_area": "Alleppey, Munnar, Wayanad & Kochi",
        "response_time": "Under 2 hours",
        "support_hours": "7 AM to 10 PM IST (24/7 on-trip assistance)",
        "group_size": "2 to 14 travelers",
        "languages": ["English", "Hindi", "Malayalam", "Tamil"],
        "cancellation_policy": "Free cancellation up to 7 days prior. Date change allowed once subject to availability.",
        "inclusions": [
            "Inspected houseboats with onboard meals",
            "Private AC cab across hill & backwater routes",
            "Authentic Ayurveda & spice plantation stops",
            "Flexible check-in and luggage assistance",
        ],
        "trust_highlights": [
            "Eco-conscious backwater & homestay partners",
            "Transparent meal and houseboat timing sheet",
            "High repeat rating from family travelers",
            "Direct local team in Kochi and Alleppey",
        ],
    },
    "Budget Yatra": {
        "hub_city": "New Delhi",
        "service_area": "North & West India value group circuits",
        "response_time": "Under 4 hours",
        "support_hours": "9 AM to 9 PM IST",
        "group_size": "4 to 25 travelers",
        "languages": ["English", "Hindi"],
        "cancellation_policy": "Free cancellation up to 5 days prior. 50% refund up to 48 hours before trip start.",
        "inclusions": [
            "Shared AC coach / tempo traveller transfers",
            "Budget-verified clean stays near transit hubs",
            "Group coordinator & fixed transparent itinerary",
            "Student and family friendly meal stops",
        ],
        "trust_highlights": [
            "Built for predictable low-cost group budgets",
            "Upfront breakdown of inclusions vs. exclusions",
            "Simple group booking with single trip lead",
            "Clear refund timeline without hidden deductions",
        ],
    },
    "Spiritual India Journeys": {
        "hub_city": "Varanasi, Uttar Pradesh",
        "service_area": "Varanasi, Rishikesh, Haridwar & Temple Trails",
        "response_time": "Under 3 hours",
        "support_hours": "6 AM to 10 PM IST (24/7 senior-care desk)",
        "group_size": "2 to 20 travelers",
        "languages": ["English", "Hindi", "Sanskrit", "Tamil"],
        "cancellation_policy": "Free cancellation up to 7 days prior. Easy date transfer for elderly travelers.",
        "inclusions": [
            "Senior-friendly relaxed pacing & minimal walking",
            "Early-morning darshan & ghat boat coordination",
            "Pure vegetarian meal stop planning",
            "Assisted station/airport pickups",
        ],
        "trust_highlights": [
            "Special care and pacing for senior travelers",
            "Respectful local guides familiar with temple timings",
            "18+ years organizing pilgrimage & yoga retreats",
            "Clear guidance on dress code and darshan passes",
        ],
    },
    "Wild Safari Co.": {
        "hub_city": "Nagpur, Maharashtra",
        "service_area": "Wildlife reserves & eco-forest circuits",
        "response_time": "Under 3 hours",
        "support_hours": "6 AM to 9 PM IST (24/7 ranger desk)",
        "group_size": "2 to 10 travelers",
        "languages": ["English", "Hindi", "Marathi"],
        "cancellation_policy": "Free cancellation up to 10 days prior (excluding non-refundable park permit fees).",
        "inclusions": [
            "Official forest-zone safari jeep coordination",
            "Trained naturalist guide for sightings & safety",
            "Eco-lodge stays close to park entry gates",
            "Pre-trip checklist for wildlife photography",
        ],
        "trust_highlights": [
            "Strict adherence to park ethics & safe distance rules",
            "Naturalists with deep regional wildlife knowledge",
            "Honest permit-fee disclosure before payment",
            "Small jeep groups for better viewing",
        ],
    },
    "Incredible India Holidays": {
        "hub_city": "Mumbai, Maharashtra",
        "service_area": "Pan-India curated & premium tours",
        "response_time": "Under 1 hour",
        "support_hours": "24/7 concierge & emergency helpline",
        "group_size": "2 to 20 travelers",
        "languages": ["English", "Hindi", "Marathi", "Gujarati", "French"],
        "cancellation_policy": "Free cancellation up to 14 days prior. Priority rebooking & dedicated concierge support.",
        "inclusions": [
            "Dedicated end-to-end travel concierge",
            "Premium 4-star/5-star verified stay options",
            "Private chauffeur & curated local experts",
            "Fast-track airport transfers and custom pacing",
        ],
        "trust_highlights": [
            "25 years of multi-state travel operations",
            "Highest customer satisfaction rating in our catalog",
            "Single point of contact from planning to return",
            "Written itinerary guarantee with itemized pricing",
        ],
    },
    "Weekend Wanderers": {
        "hub_city": "Bengaluru, Karnataka",
        "service_area": "South & West India short weekend escapes",
        "response_time": "Under 2 hours",
        "support_hours": "9 AM to 11 PM IST",
        "group_size": "2 to 14 travelers",
        "languages": ["English", "Hindi", "Kannada"],
        "cancellation_policy": "Free cancellation up to 5 days prior. Instant wallet credit option for last-minute shifts.",
        "inclusions": [
            "Friday-night to Sunday-evening optimized schedules",
            "Boutique hostels, stays & café trails",
            "Local activity booking & flexible free time",
            "Quick WhatsApp trip updates",
        ],
        "trust_highlights": [
            "Designed for solo, couple, and young group trips",
            "Fast digital itinerary & zero paperwork",
            "Transparent per-person cost splits",
            "Curated offbeat spots beyond crowded tours",
        ],
    },
    "Southern Splendour": {
        "hub_city": "Chennai, Tamil Nadu",
        "service_area": "Karnataka, Tamil Nadu & Kerala circuits",
        "response_time": "Under 3 hours",
        "support_hours": "7 AM to 10 PM IST",
        "group_size": "2 to 16 travelers",
        "languages": ["English", "Tamil", "Kannada", "Telugu", "Hindi"],
        "cancellation_policy": "Free cancellation up to 7 days prior. 50% refund between 3 and 6 days.",
        "inclusions": [
            "Comfortable AC intercity travel & local cabs",
            "Temple heritage & hill-station route expertise",
            "Authentic regional vegetarian & local cuisine stops",
            "Family-paced sightseeing schedules",
        ],
        "trust_highlights": [
            "Strong multi-state South India local network",
            "Multilingual drivers and local guides",
            "Clear daily drive-time estimates upfront",
            "Reliable family and senior-friendly itineraries",
        ],
    },
}


def get_trust_profile(agency_name):
    """Return merged trust profile + real Google Maps search URL for an agency."""
    specific = AGENCY_TRUST_PROFILES.get(agency_name, {})
    profile = {**DEFAULT_TRUST_PROFILE, **specific}
    hub = profile.get("hub_city") or "India"
    query = quote_plus(f"{agency_name} travel agency {hub}")
    profile["google_maps_url"] = f"https://www.google.com/maps/search/?api=1&query={query}"
    return profile
