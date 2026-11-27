"""Fill an empty database with mock data so the app has something to show.

Usage: python -m app.db.seed_demo

Creates a fictional shop with categories, suppliers, two warehouses, products,
stock ins and about two months of stock outs. It only runs when there are no
products yet, so it never touches a database that is already in use. All
names are made up.
"""

import math
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.api.v1.endpoints.sales import create_sale
from app.db.models.category import Category
from app.db.models.company import CompanyProfile
from app.db.models.product import Product
from app.db.models.sale import Sale, StockOutReason
from app.db.models.stock_movement import MovementReason, StockMovement
from app.db.models.supplier import Supplier
from app.db.models.user import User
from app.db.models.warehouse import StockLevel, Warehouse
from app.db.seed import seed_all
from app.db.session import SessionLocal
from app.schemas.sale import SaleCreate, SaleItemCreate
from app.services.stock import change_stock

DAYS = 60

COMPANY = {
    "name": "Demo Corner Shop",
    "description": "A fictional shop filled with mock data to explore Stock Flow.",
    "currency": "USD",
}

CATEGORIES = ["Beverages", "Snacks", "Cleaning", "Stationery", "Produce"]

SUPPLIERS = [
    {"name": "Northwind Wholesale", "contact_name": "Alex Morgan", "email": "orders@northwind.example"},
    {"name": "Blue Harbor Foods", "contact_name": "Sam Lee", "email": "sales@blueharbor.example"},
    {"name": "Paper & Co.", "contact_name": "Jordan Ray", "email": "hello@paperco.example"},
]

# name, barcode, category, unit, price, cost, min stock, supplier, opening stock, daily demand
PRODUCTS = [
    ("Sparkling Water 500 ml", "DEMO-0001", "Beverages", "pcs", "0.90", "0.40", 24, 0, 160, 5),
    ("Orange Juice 1 l", "DEMO-0002", "Beverages", "pcs", "2.40", "1.30", 12, 1, 70, 2),
    ("Cold Brew Coffee", "DEMO-0003", "Beverages", "pcs", "3.20", "1.70", 10, 1, 45, 2),
    ("Green Tea (20 bags)", "DEMO-0004", "Beverages", "box", "4.50", "2.20", 6, 1, 30, 1),
    ("Salted Crisps", "DEMO-0005", "Snacks", "pcs", "1.50", "0.70", 20, 1, 120, 4),
    ("Dark Chocolate Bar", "DEMO-0006", "Snacks", "pcs", "2.10", "1.00", 15, 1, 90, 3),
    ("Mixed Nuts", "DEMO-0007", "Snacks", "kg", "14.00", "8.50", 2, 1, 12, 0.3),
    ("Dish Soap", "DEMO-0008", "Cleaning", "pcs", "3.80", "1.90", 8, 0, 40, 1),
    ("Paper Towels (6 rolls)", "DEMO-0009", "Cleaning", "pack", "6.90", "3.60", 6, 0, 28, 1),
    ("Glass Cleaner", "DEMO-0010", "Cleaning", "pcs", "4.20", "2.10", 5, 0, 22, 0.5),
    ("A4 Notebook", "DEMO-0011", "Stationery", "pcs", "2.80", "1.20", 10, 2, 60, 1.5),
    ("Ballpoint Pens (10)", "DEMO-0012", "Stationery", "box", "3.50", "1.50", 5, 2, 25, 0.6),
    ("Sticky Notes", "DEMO-0013", "Stationery", "pack", "1.90", "0.80", 8, 2, 35, 0.8),
    ("Apples", "DEMO-0014", "Produce", "kg", "2.60", "1.40", 10, 1, 60, 3),
    ("Bananas", "DEMO-0015", "Produce", "kg", "1.80", "0.90", 10, 1, 55, 3),
]


def _set_created_at(db: Session, when: datetime) -> None:
    """Backdate the movements that are waiting to be written."""
    for obj in db.new:
        if isinstance(obj, StockMovement):
            obj.created_at = when


def _restock(db: Session, product: Product, warehouse: Warehouse, quantity, supplier: Supplier, user: User, when):
    change_stock(
        db,
        product,
        warehouse,
        Decimal(str(quantity)),
        MovementReason.RESTOCK,
        user_id=user.id,
        supplier_id=supplier.id,
        unit_cost=product.cost_price,
        document_no=f"DEMO-INV-{when:%m%d}-{product.id:02d}",
    )
    _set_created_at(db, when)


def _on_hand(db: Session, product: Product, warehouse: Warehouse) -> Decimal:
    level = db.get(StockLevel, (product.id, warehouse.id))
    return Decimal(level.quantity) if level else Decimal("0")


def _quantity(unit: str, demand: float, rng: random.Random) -> Decimal:
    if unit in ("kg", "l"):
        return Decimal(str(round(rng.uniform(0.3, 1.0) * max(demand, 0.5), 1) or 0.5))
    return Decimal(rng.randint(1, max(1, round(demand))))


def _stock_out(db: Session, user: User, warehouse: Warehouse, lines, reason: str, when: datetime) -> None:
    data = SaleCreate(
        items=[SaleItemCreate(product_id=p.id, quantity=q) for p, q in lines],
        reason=reason,
        warehouse_id=warehouse.id,
    )
    sale = create_sale(data=data, db=db, current_user=user)
    db.query(Sale).filter(Sale.id == sale.id).update({"created_at": when})
    db.query(StockMovement).filter(StockMovement.sale_id == sale.id).update({"created_at": when})
    db.commit()


def seed_demo(db: Session) -> bool:
    if db.query(Product).first():
        print("Products already exist, demo data skipped.")
        return False

    rng = random.Random(42)
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    start = now - timedelta(days=DAYS)

    admin = db.query(User).filter(User.username == "admin").one()
    cashier = db.query(User).filter(User.username == "cashier").first() or admin
    main = db.query(Warehouse).filter(Warehouse.is_default.is_(True)).one()
    branch = Warehouse(name="Branch Store", is_active=True)
    db.add(branch)

    profile = db.get(CompanyProfile, 1) or CompanyProfile(id=1)
    for field, value in COMPANY.items():
        setattr(profile, field, value)
    db.add(profile)

    categories = {name: Category(name=name) for name in CATEGORIES}
    suppliers = [Supplier(**data) for data in SUPPLIERS]
    db.add_all([*categories.values(), *suppliers])
    db.flush()

    # Products that are left to run low, so the dashboard has something to warn about.
    running_low = {"DEMO-0003", "DEMO-0009", "DEMO-0014"}
    catalog = []
    for name, barcode, category, unit, price, cost, min_stock, supplier, opening, demand in PRODUCTS:
        product = Product(
            name=name,
            barcode=barcode,
            category_id=categories[category].id,
            unit=unit,
            price=Decimal(price),
            cost_price=Decimal(cost),
            min_stock=Decimal(min_stock),
        )
        db.add(product)
        db.flush()
        catalog.append((product, suppliers[supplier], opening, demand))
        _restock(db, product, main, opening, suppliers[supplier], admin, start)
        if barcode not in running_low and rng.random() < 0.5:
            _restock(db, product, branch, max(1, opening // 4), suppliers[supplier], admin, start)
    db.commit()

    sold = {product.id: Decimal("0") for product, *_ in catalog}

    for day in range(1, DAYS + 1):
        when = start + timedelta(days=day, hours=rng.randint(9, 18))

        # A weekly delivery replaces what was sold since the last one.
        if day % 7 == 0 and day < DAYS - 3:
            for product, supplier, _, _ in catalog:
                if product.barcode not in running_low and sold[product.id] > 0:
                    _restock(db, product, main, math.ceil(sold[product.id]), supplier, admin, when)
                    sold[product.id] = Decimal("0")
            db.commit()

        for _ in range(rng.randint(4, 8)):
            picks = rng.sample(catalog, rng.randint(1, 4))
            lines = []
            for product, _, _, demand in picks:
                quantity = _quantity(product.unit, demand, rng)
                floor = Decimal(product.min_stock) * Decimal("0.4")
                if _on_hand(db, product, main) - quantity >= floor:
                    lines.append((product, quantity))
                    sold[product.id] += quantity
            if lines:
                user = cashier if rng.random() < 0.7 else admin
                _stock_out(db, user, main, lines, StockOutReason.SALE, when + timedelta(minutes=rng.randint(0, 50)))

        if day % 10 == 0:
            product = rng.choice([p for p, *_ in catalog if p.unit in ("kg", "pcs")])
            quantity = Decimal("1") if product.unit == "pcs" else Decimal("0.5")
            if _on_hand(db, product, main) > quantity:
                _stock_out(db, admin, main, [(product, quantity)], StockOutReason.WASTE, when)

    print(f"Demo data created: {len(catalog)} products, {db.query(Sale).count()} stock outs.")
    return True


def main() -> None:
    seed_all()
    with SessionLocal() as db:
        seed_demo(db)


if __name__ == "__main__":
    main()
