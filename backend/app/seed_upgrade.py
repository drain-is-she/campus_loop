"""Idempotent additions to the fictional CampusLoop demonstration."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from .database import SessionLocal
from . import models as m
from .services import update_matches

LOCATIONS = [
    ("Academic Block", "Academic"), ("Auditorium", "Events"),
    ("Cafeteria", "Commons"), ("Hostel A Block", "Hostels"),
    ("Hostel B Block", "Hostels"), ("Hostel C Block", "Hostels"),
    ("Library", "Academic"), ("Robotics Laboratory", "Labs"),
    ("Sports Complex", "Sports"), ("University Reception", "Services"),
    ("Campus Security Desk", "Services"),
]

EXTRA_ITEMS = [
    ("ESP32 development board", "Robotics components", "Working Wi-Fi development board for IoT builds.", "Robotics Laboratory"),
    ("Raspberry Pi 4 starter kit", "Robotics components", "Board, power adapter and case for short project loans.", "Academic Block"),
    ("Soldering toolkit", "Tools", "Temperature-controlled iron and basic soldering accessories.", "Robotics Laboratory"),
    ("Robotics chassis and wheels", "Project materials", "Two-wheel chassis with mounting hardware for prototypes.", "Robotics Laboratory"),
    ("Mini breadboard kit", "Robotics components", "Compact breadboards and jumper wire bundle.", "Hostel A Block"),
    ("Hostel desk lamp", "Hostel essentials", "Adjustable lamp for late-night study sessions.", "Hostel B Block"),
    ("Electric kettle", "Hostel essentials", "Small kettle; use only where hostel rules permit.", "Hostel C Block"),
    ("Laptop stand", "Hostel essentials", "Foldable ergonomic laptop stand.", "Library"),
    ("Python programming textbook", "Books", "A beginner-friendly programming reference.", "Library"),
    ("HDMI cable", "Electronics", "Two-metre cable for class presentations.", "Academic Block"),
    ("USB-C hub", "Electronics", "Multi-port hub with HDMI and USB connections.", "Academic Block"),
    ("Safety goggles", "Laboratory equipment", "Clean protective eyewear for lab work.", "Robotics Laboratory"),
    ("Sketchbook and markers", "Stationery", "Drawing supplies for design coursework.", "Hostel A Block"),
    ("Badminton shuttle set", "Sports equipment", "Reusable shuttle set for weekend games.", "Sports Complex"),
]

EXTRA_PAIRS = [
    ("Black boAt earbuds", "Black wireless earphones", "Electronics", "Black", "boAt", "Library", "Library entrance"),
    ("Blue insulated water bottle", "Blue steel water bottle", "Bottle", "Blue", "", "Sports Complex", "Sports Complex"),
    ("Silver bicycle keyring", "Silver keys with cycle ring", "Keys", "Silver", "", "Hostel A Block", "Hostel A Block"),
]


def upgrade_demo():
    with SessionLocal() as db:
        if not db.scalar(select(m.User.id).limit(1)):
            print("Base demo users are required before the upgrade seed.")
            return
        for name, area in LOCATIONS:
            if not db.scalar(select(m.CampusLocation.id).where(m.CampusLocation.name == name)):
                db.add(m.CampusLocation(name=name, area=area))
        for i, (name, category, description, location) in enumerate(EXTRA_ITEMS):
            if not db.scalar(select(m.Item.id).where(m.Item.name == name)):
                db.add(m.Item(owner_id=i % 28 + 1, name=name, category=category,
                              description=description, pickup_location=location,
                              condition="Good", max_days=5))
        db.commit()
        for i, (lost_name, found_name, category, color, brand, lost_place, found_place) in enumerate(EXTRA_PAIRS):
            when = datetime.now(timezone.utc) - timedelta(days=i + 1)
            lost = db.scalar(select(m.LostFound).where(m.LostFound.kind == "lost", m.LostFound.name == lost_name))
            if not lost:
                lost = m.LostFound(kind="lost", owner_id=i + 2, name=lost_name,
                    category=category, color=color, brand=brand, location=lost_place,
                    description=f"Missing around {lost_place}; please check with me before handing it over.",
                    private_details=f"Fictional private marking for demo pair {i + 1}",
                    event_at=when)
                db.add(lost)
            found = db.scalar(select(m.LostFound).where(m.LostFound.kind == "found", m.LostFound.name == found_name))
            if not found:
                found = m.LostFound(kind="found", owner_id=i + 14, name=found_name,
                    category=category, color=color, brand=brand, location=found_place,
                    description=f"Found near {found_place}; kept safely for the owner.",
                    verification_question="Describe a private mark, paired device name, or other detail only the owner would know.",
                    handover_location="Campus Security Desk", event_at=when + timedelta(hours=2))
                db.add(found)
            db.commit()
            update_matches(db, lost)
        for name in ["Campus Hero", "Lost & Found Detective", "Robotics Wizard",
                     "Exam Saviour", "Super Lender", "Knowledge Dealer", "Hostel MVP"]:
            if not db.scalar(select(m.Badge.id).where(m.Badge.name == name)):
                db.add(m.Badge(name=name, description="Earned through verified contributions in the fictional demo."))
        db.commit()
        print("CampusLoop demo upgraded with locations, varied items, and matched reports.")


if __name__ == "__main__":
    from .migrate import migrate
    migrate()
    upgrade_demo()
