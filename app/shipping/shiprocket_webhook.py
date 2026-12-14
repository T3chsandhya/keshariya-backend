"""Shiprocket tracking webhook → shipment + order status sync."""

import logging
import re

from fastapi import HTTPException
from sqlalchemy import or_, select

from app.common import utcnow
from app.config import settings
from app.database import AsyncSessionLocal
from app.models import Order, Shipment

logger = logging.getLogger("shipping")

# Shipment lifecycle codes (use shipment_status_id, not current_status_id).
_SHIPPED_IDS = {6, 17, 18, 38, 39, 41, 42, 46, 48, 49, 50, 51, 54, 55, 56}
_DELIVERED_IDS = {7, 10, 23, 26}
_CANCELLED_IDS = {8, 16, 45}


def _slugify(label: str | None) -> str:
    if not label:
        return ""
    s = re.sub(r"[^a-z0-9]+", "_", str(label).strip().lower())
    return s.strip("_") or "updated"


def _map_order_status(status_id: int | None, status_label: str | None) -> str | None:
    if status_id in _DELIVERED_IDS:
        return "delivered"
    if status_id in _SHIPPED_IDS:
        return "shipped"
    if status_id in _CANCELLED_IDS:
        return None
    if status_id in {5, 19, 52}:
        return "processing"
    label = (status_label or "").lower()
    if "deliver" in label and "undeliver" not in label:
        return "delivered"
    if any(
        k in label
        for k in ("transit", "shipped", "pickup", "manifest", "out for delivery", "picked")
    ):
        return "shipped"
    return None


def verify_webhook_token(x_api_key: str | None) -> None:
    expected = (settings.SHIPROCKET_WEBHOOK_TOKEN or "").strip()
    if not expected:
        return
    if (x_api_key or "").strip() != expected:
        raise HTTPException(status_code=401, detail="Invalid webhook token")


async def handle_tracking_webhook(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid payload")

    channel_order_id = str(payload.get("order_id") or "").strip()
    sr_order_id = payload.get("sr_order_id")
    awb = str(payload.get("awb") or "").strip() or None
    courier = str(payload.get("courier_name") or "").strip() or None
    status_id = payload.get("shipment_status_id")
    try:
        status_id_int = int(status_id) if status_id is not None else None
    except (TypeError, ValueError):
        status_id_int = None

    status_label = (
        payload.get("shipment_status")
        or payload.get("current_status")
        or payload.get("sr_status_label")
        or ""
    )
    status_slug = _slugify(status_label) or "updated"

    async with AsyncSessionLocal() as db:
        shipment = None
        if sr_order_id is not None:
            sr_key = str(sr_order_id)
            result = await db.execute(
                select(Shipment)
                .where(
                    or_(
                        Shipment.shiprocket_order_id == sr_key,
                        Shipment.shiprocket_shipment_id == sr_key,
                    )
                )
                .limit(1)
            )
            shipment = result.scalar_one_or_none()

        if not shipment and channel_order_id:
            result = await db.execute(
                select(Shipment).where(Shipment.order_id == channel_order_id).limit(1)
            )
            shipment = result.scalar_one_or_none()

        if not shipment and awb:
            result = await db.execute(
                select(Shipment).where(Shipment.awb_code == awb).limit(1)
            )
            shipment = result.scalar_one_or_none()

        if not shipment:
            logger.warning(
                "Shiprocket webhook: no shipment for order_id=%s sr_order_id=%s awb=%s",
                channel_order_id,
                sr_order_id,
                awb,
            )
            return {"ok": True, "matched": False}

        if awb:
            shipment.awb_code = awb
            if not shipment.tracking_url:
                shipment.tracking_url = f"https://shiprocket.co/tracking/{awb}"
        if courier:
            shipment.courier_name = courier
        if sr_order_id is not None and not shipment.shiprocket_order_id:
            shipment.shiprocket_order_id = str(sr_order_id)

        shipment.status = status_slug
        shipment.updated_at = utcnow()

        order_result = await db.execute(
            select(Order).where(Order.id == shipment.order_db_id)
        )
        order = order_result.scalar_one_or_none()
        order_status_update = None
        if order and (order.order_status or "").lower() != "cancelled":
            mapped = _map_order_status(status_id_int, str(status_label))
            if mapped and order.order_status != mapped:
                order.order_status = mapped
                order.updated_at = utcnow()
                order_status_update = mapped

        await db.commit()

        logger.info(
            "Shiprocket webhook → %s status=%s order_status=%s awb=%s",
            shipment.order_id,
            status_slug,
            order_status_update or "(unchanged)",
            awb,
        )
        return {
            "ok": True,
            "matched": True,
            "order_id": shipment.order_id,
            "shipment_status": status_slug,
            "order_status": order_status_update,
        }