"""
Seed 12 sneakers into Supabase for testing the mobile app data flow.
Run once, then delete this file. Never run against production.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.supabase_client import get_supabase_admin

SEED = [
    # (name, brand, size, condition, price_mwk)
    ("Air Jordan 1 Retro", "Jordan", "42", "Like New", 120000),
    ("Yeezy Boost 350", "Adidas", "43", "Good", 95000),
    ("Air Force 1 White", "Nike", "41", "Like New", 85000),
    ("Adidas Samba OG", "Adidas", "40", "Good", 75000),
    ("Nike Dunk Low Panda", "Nike", "42", "Like New", 110000),
    ("New Balance 550", "New Balance", "41", "Good", 92000),
    ("Jordan 4 Bred", "Jordan", "44", "Good", 145000),
    ("Nike Air Max 90", "Nike", "43", "Fair", 68000),
    ("Adidas Ultraboost 22", "Adidas", "42", "Like New", 105000),
    ("Puma Suede Classic", "Puma", "40", "Good", 55000),
    ("Air Jordan 11 Concord", "Jordan", "43", "Like New", 165000),
    ("Nike SB Dunk Low", "Nike", "41", "Good", 98000),
]


def main():
    admin = get_supabase_admin()

    # Need a seller_id — pick any existing user from auth.users
    users = admin.auth.admin.list_users()
    if not users:
        print("ERROR: No users in auth.users. Register at least one account first.")
        return

    seller_id = users[0].id
    print(f"Using seller_id: {seller_id}")

    rows = [
        {
            "seller_id": seller_id,
            "name": name,
            "brand": brand,
            "size": size,
            "condition": condition,
            "price_mwk": price,
            "image_path": None,
            "status": "active",
        }
        for (name, brand, size, condition, price) in SEED
    ]

    response = admin.table("sneakers").insert(rows).execute()
    print(f"Inserted {len(response.data)} rows.")
    for r in response.data:
        print(f"  - {r['name']} ({r['brand']}) MK {r['price_mwk']:,}")


if __name__ == "__main__":
    main()