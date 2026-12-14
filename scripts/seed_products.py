import asyncio
import sys
from pathlib import Path
import re

# Add backend to python path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import AsyncSessionLocal
from app.models import Product, Category, ProductImage
from sqlalchemy import select

# weight is in grams (see app.orders.models.total_cart_weight_grams)
PRODUCTS_DATA = [
    {
        "name": "Governor Tea Premium Blend 500g",
        "description": "Signature Governor Tea blend — carefully selected leaves, rich aroma, and consistent taste. No adulteration, no artificial colours.",
        "price": 249.0,
        "mrp": 299.0,
        "category_name": "Governor Tea",
        "stock": 100,
        "unit": "pack",
        "weight": 500,
        "is_featured": True,
        "tags": ["governor", "tea", "blend"],
    },
    {
        "name": "Everyday Strong Leaf Tea 250g",
        "description": "Robust loose-leaf tea for daily cups. Evaluated by experienced tea tasters for natural colour and full-bodied flavour.",
        "price": 149.0,
        "mrp": 179.0,
        "category_name": "Loose Tea",
        "stock": 120,
        "unit": "pack",
        "weight": 250,
        "is_featured": True,
        "tags": ["loose", "leaf", "strong"],
    },
    {
        "name": "Classic Tea Bags Box (25 bags)",
        "description": "Convenient tea bags from quality-assured blends. Fresh, pure tea for home and office.",
        "price": 99.0,
        "mrp": 129.0,
        "category_name": "Tea Bags",
        "stock": 80,
        "unit": "box",
        "weight": 50,
        "is_featured": False,
        "tags": ["tea-bags", "classic"],
    },
]

def slugify(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_-]+", "-", s)
    return s

async def seed_products():
    async with AsyncSessionLocal() as session:
        for data in PRODUCTS_DATA:
            cat_result = await session.execute(
                select(Category).where(Category.name == data["category_name"])
            )
            category = cat_result.scalar_one_or_none()
            if not category:
                category = Category(
                    name=data["category_name"],
                    slug=slugify(data["category_name"]),
                    is_active=True,
                )
                session.add(category)
                await session.flush()

            existing = await session.execute(
                select(Product).where(Product.slug == slugify(data["name"]))
            )
            if existing.scalar_one_or_none():
                continue

            product = Product(
                name=data["name"],
                slug=slugify(data["name"]),
                description=data["description"],
                price=data["price"],
                mrp=data["mrp"],
                category=data["category_name"],
                category_id=category.id,
                stock=data["stock"],
                unit=data["unit"],
                weight=data["weight"],
                is_featured=data["is_featured"],
                is_active=True,
                tags=data["tags"],
            )
            session.add(product)
            await session.flush()

            if data.get("image_url"):
                session.add(
                    ProductImage(
                        product_id=product.id,
                        url=data["image_url"],
                        position=0,
                    )
                )

        await session.commit()
        print("Keshariya Tea sample products seeded")


if __name__ == "__main__":
    asyncio.run(seed_products())