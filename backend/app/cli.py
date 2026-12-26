"""Management commands.

  python -m app.cli create-admin --email admin@example.com --name "Admin" --password '...'
  python -m app.cli seed-demo-investors          # demo investor accounts for presentations
"""
from __future__ import annotations

import argparse
import getpass

from app.core.security import hash_password
from app.db.session import session_scope
from app.models import InvestorProfile, Role, User
from app.services.ai.client import AIError, embed_text

DEMO_INVESTORS = [
    {"email": "priya@demo-ventures.test", "name": "Priya Sharma", "firm": "Northstar Ventures", "title": "Partner",
     "sectors": ["Fintech", "SaaS", "AI / ML"], "stages": ["Pre-seed", "Seed"], "min": 100000, "max": 1000000,
     "thesis": "B2B software and fintech infrastructure for emerging markets, especially SMB tooling and payments."},
    {"email": "daniel@demo-ventures.test", "name": "Daniel Okafor", "firm": "Greenfield Capital", "title": "Principal",
     "sectors": ["Climate / Cleantech", "Agritech", "Food & Beverage"], "stages": ["Seed", "Series A"], "min": 250000, "max": 3000000,
     "thesis": "Climate, agriculture and food-system companies with measurable impact and real revenue."},
    {"email": "mei@demo-ventures.test", "name": "Mei Lin", "firm": "Lighthouse Angels", "title": "Angel investor",
     "sectors": ["Edtech", "Healthtech", "Consumer"], "stages": ["Idea", "Pre-seed", "Seed"], "min": 25000, "max": 250000,
     "thesis": "Consumer, education and health products that improve everyday lives, founder-market fit matters most."},
]


def create_admin(email: str, name: str, password: str | None) -> None:
    password = password or getpass.getpass("Password: ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters")
    with session_scope() as db:
        if db.query(User).filter_by(email=email.lower()).first():
            raise SystemExit("User already exists")
        db.add(User(email=email.lower(), full_name=name, password_hash=hash_password(password), role=Role.ADMIN))
    print(f"Admin {email} created")


def seed_demo_investors(password: str) -> None:
    with session_scope() as db:
        for inv in DEMO_INVESTORS:
            if db.query(User).filter_by(email=inv["email"]).first():
                print("exists:", inv["email"])
                continue
            u = User(email=inv["email"], full_name=inv["name"], password_hash=hash_password(password), role=Role.INVESTOR)
            db.add(u)
            db.flush()
            try:
                emb = embed_text(f"{inv['thesis']} Sectors: {', '.join(inv['sectors'])}. Stages: {', '.join(inv['stages'])}")
            except AIError:
                emb = None
            db.add(InvestorProfile(user_id=u.id, firm_name=inv["firm"], title=inv["title"], sectors=inv["sectors"], stages=inv["stages"],
                                   geographies=[], check_size_min=inv["min"], check_size_max=inv["max"], thesis=inv["thesis"],
                                   thesis_embedding=emb))
            print("created:", inv["email"])


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("create-admin")
    a.add_argument("--email", required=True)
    a.add_argument("--name", default="Admin")
    a.add_argument("--password")
    s = sub.add_parser("seed-demo-investors")
    s.add_argument("--password", required=True, help="password for all demo investor accounts")
    args = ap.parse_args()
    if args.cmd == "create-admin":
        create_admin(args.email, args.name, args.password)
    else:
        seed_demo_investors(args.password)


if __name__ == "__main__":
    main()
