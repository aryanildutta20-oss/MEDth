"""My Store Pharmacy Portal router: catalogue, inventory, Rx guard, privacy-preserving stock enquiries, orders."""
from __future__ import annotations

import json
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.adapters.external import payment_adapter
from app.core.audit import log_audit
from app.core.deps import AuthContext, get_current_auth, require_roles
from app.core.security import utcnow
from app.db.session import get_db
from app.models.entities import (
    Medication,
    Notification,
    Patient,
    Payment,
    Pharmacy,
    PharmacyInventory,
    PharmacyOrder,
    Prescription,
    StockEnquiry,
)

router = APIRouter(prefix="/pharmacy", tags=["My Store Pharmacy"])


class InventoryCreate(BaseModel):
    medicine_name: str
    brand_name: str
    generic_name: str
    strength: str
    category: str = "General"
    unit_price: float
    stock_quantity: int = 0
    requires_prescription: bool = False


class InventoryUpdate(BaseModel):
    unit_price: Optional[float] = None
    stock_quantity: Optional[int] = None
    is_available: Optional[bool] = None


class StockEnquiryCreate(BaseModel):
    medicine_names: list[str]
    area_filter: str = ""
    pharmacy_ids: list[str] = Field(default_factory=list)


class StockEnquiryRespond(BaseModel):
    quoted_total: float
    availability_summary: str


class OrderCreateRequest(BaseModel):
    pharmacy_id: str
    items: list[dict]  # [{inventory_id, quantity}]
    payment_method: str = "ONLINE"  # ONLINE | COD
    delivery_address: str
    prescription_id: Optional[str] = None


class OrderStatusUpdate(BaseModel):
    order_status: Optional[str] = None  # Confirmed | Processing | Dispatched | Delivered | Cancelled
    rx_verified_status: Optional[str] = None  # verified | rejected


@router.get("/stores")
def list_pharmacies(area: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Pharmacy).filter(Pharmacy.is_active == True)  # noqa: E712
    if area:
        q = q.filter(Pharmacy.area.ilike(f"%{area}%"))
    rows = q.all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "area": p.area,
            "address": p.address,
            "contact_number": p.contact_number,
            "is_verified": p.is_verified,
            "supports_cod": p.supports_cod,
            "license_number": p.license_number,
        }
        for p in rows
    ]


@router.get("/catalog")
def browse_catalog(
    q: Optional[str] = None,
    pharmacy_id: Optional[str] = None,
    rx_only: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    query = db.query(PharmacyInventory, Pharmacy).join(Pharmacy, PharmacyInventory.pharmacy_id == Pharmacy.id)
    if pharmacy_id:
        query = query.filter(PharmacyInventory.pharmacy_id == pharmacy_id)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            (PharmacyInventory.medicine_name.ilike(term))
            | (PharmacyInventory.brand_name.ilike(term))
            | (PharmacyInventory.generic_name.ilike(term))
        )
    if rx_only is not None:
        query = query.filter(PharmacyInventory.requires_prescription == rx_only)
    rows = query.order_by(PharmacyInventory.medicine_name.asc()).all()
    return [
        {
            "id": inv.id,
            "pharmacy_id": ph.id,
            "pharmacy_name": ph.name,
            "pharmacy_area": ph.area,
            "medicine_name": inv.medicine_name,
            "brand_name": inv.brand_name,
            "generic_name": inv.generic_name,
            "strength": inv.strength,
            "category": inv.category,
            "unit_price": inv.unit_price,
            "stock_quantity": inv.stock_quantity,
            "is_available": inv.is_available and inv.stock_quantity > 0,
            "requires_prescription": inv.requires_prescription,
            "is_demo_inventory": True,
        }
        for inv, ph in rows
    ]


@router.post("/inventory", status_code=201)
def add_inventory_item(
    payload: InventoryCreate,
    auth: AuthContext = Depends(require_roles("pharmacist")),
    db: Session = Depends(get_db),
):
    if not auth.pharmacy_id:
        raise HTTPException(status_code=403, detail="Pharmacy tenant not linked")
    item = PharmacyInventory(
        pharmacy_id=auth.pharmacy_id,
        medicine_name=payload.medicine_name,
        brand_name=payload.brand_name,
        generic_name=payload.generic_name,
        strength=payload.strength,
        category=payload.category,
        unit_price=payload.unit_price,
        stock_quantity=payload.stock_quantity,
        is_available=payload.stock_quantity > 0,
        requires_prescription=payload.requires_prescription,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "medicine_name": item.medicine_name}


@router.patch("/inventory/{item_id}")
def update_inventory_item(
    item_id: str,
    payload: InventoryUpdate,
    auth: AuthContext = Depends(require_roles("pharmacist")),
    db: Session = Depends(get_db),
):
    item = db.query(PharmacyInventory).filter(
        PharmacyInventory.id == item_id, PharmacyInventory.pharmacy_id == auth.pharmacy_id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    if payload.unit_price is not None:
        item.unit_price = payload.unit_price
    if payload.stock_quantity is not None:
        item.stock_quantity = payload.stock_quantity
    if payload.is_available is not None:
        item.is_available = payload.is_available
    db.commit()
    return {"id": item.id, "unit_price": item.unit_price, "stock_quantity": item.stock_quantity, "is_available": item.is_available}


@router.post("/stock-enquiries", status_code=201)
def send_privacy_preserving_stock_enquiry(
    payload: StockEnquiryCreate,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    """Privacy-preserving routing: sends ONLY medicine names/quantities to opted-in pharmacies.
    NEVER broadcasts full medical history or unrelated prescriptions."""
    if not payload.medicine_names:
        raise HTTPException(status_code=400, detail="Provide at least one medicine name")

    q = db.query(Pharmacy).filter(Pharmacy.is_active == True)  # noqa: E712
    if payload.pharmacy_ids:
        q = q.filter(Pharmacy.id.in_(payload.pharmacy_ids))
    elif payload.area_filter:
        q = q.filter(Pharmacy.area.ilike(f"%{payload.area_filter}%"))
    targets = q.all()
    if not targets:
        raise HTTPException(status_code=404, detail="No pharmacies matched your selection/area")

    created = []
    for ph in targets:
        # Compute automated preview stock quote from pharmacy inventory
        matched_price = 0.0
        matched_names = []
        for med_name in payload.medicine_names:
            inv = (
                db.query(PharmacyInventory)
                .filter(
                    PharmacyInventory.pharmacy_id == ph.id,
                    PharmacyInventory.medicine_name.ilike(f"%{med_name.strip()}%"),
                    PharmacyInventory.is_available == True,  # noqa: E712
                )
                .first()
            )
            if inv and inv.stock_quantity > 0:
                matched_price += inv.unit_price
                matched_names.append(f"{inv.medicine_name} (₹{inv.unit_price:.0f})")
        enq = StockEnquiry(
            patient_id=auth.patient_id,
            pharmacy_id=ph.id,
            requested_items_json=json.dumps(payload.medicine_names),
            area_filter=payload.area_filter,
            status="pending",
            quoted_total=matched_price if matched_names else None,
            availability_summary=(
                f"In stock: {', '.join(matched_names)}" if matched_names else "Checking local stock availability"
            ),
        )
        db.add(enq)
        db.flush()
        created.append(
            {
                "id": enq.id,
                "pharmacy_id": ph.id,
                "pharmacy_name": ph.name,
                "pharmacy_area": ph.area,
                "status": enq.status,
                "shared_fields": ["medicine_names_only"],
                "medical_history_shared": False,
            }
        )
    log_audit(
        db,
        action="pharmacy.privacy_safe_enquiry_sent",
        entity_type="stock_enquiry",
        actor_user_id=auth.user.id,
        actor_role="patient",
        metadata={"pharmacy_count": len(created), "medical_history_shared": False},
    )
    db.commit()
    return created


@router.get("/stock-enquiries")
def list_stock_enquiries(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    q = db.query(StockEnquiry, Pharmacy).join(Pharmacy, StockEnquiry.pharmacy_id == Pharmacy.id)
    if auth.role == "patient":
        q = q.filter(StockEnquiry.patient_id == auth.patient_id)
    elif auth.role == "pharmacist":
        q = q.filter(StockEnquiry.pharmacy_id == auth.pharmacy_id)
    else:
        raise HTTPException(status_code=403, detail="Unauthorized")
    rows = q.order_by(StockEnquiry.created_at.desc()).all()
    return [
        {
            "id": e.id,
            "pharmacy_id": ph.id,
            "pharmacy_name": ph.name,
            "pharmacy_area": ph.area,
            "requested_items": json.loads(e.requested_items_json or "[]"),
            "status": e.status,
            "quoted_total": e.quoted_total,
            "availability_summary": e.availability_summary,
            "created_at": e.created_at.isoformat(),
            "responded_at": e.responded_at.isoformat() if e.responded_at else None,
        }
        for e, ph in rows
    ]


@router.post("/stock-enquiries/{enquiry_id}/respond")
def respond_to_enquiry(
    enquiry_id: str,
    payload: StockEnquiryRespond,
    auth: AuthContext = Depends(require_roles("pharmacist")),
    db: Session = Depends(get_db),
):
    e = db.query(StockEnquiry).filter(StockEnquiry.id == enquiry_id, StockEnquiry.pharmacy_id == auth.pharmacy_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Enquiry not found")
    e.quoted_total = payload.quoted_total
    e.availability_summary = payload.availability_summary
    e.status = "responded"
    e.responded_at = utcnow()
    pat = db.query(Patient).filter(Patient.id == e.patient_id).first()
    if pat:
        db.add(
            Notification(
                user_id=pat.user_id,
                category="pharmacy",
                title="Pharmacy Stock Response",
                message=f"Availability confirmed (Quote ₹{payload.quoted_total:.2f}): {payload.availability_summary}",
                action_route="/pharmacy",
            )
        )
    db.commit()
    return {"id": e.id, "status": "responded", "quoted_total": e.quoted_total}


@router.post("/orders", status_code=201)
def place_order(
    payload: OrderCreateRequest,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Order must include at least one medicine")

    total = 0.0
    requires_rx = False
    line_items = []
    for entry in payload.items:
        inv = db.query(PharmacyInventory).filter(
            PharmacyInventory.id == entry.get("inventory_id"),
            PharmacyInventory.pharmacy_id == payload.pharmacy_id,
        ).first()
        if not inv or not inv.is_available:
            raise HTTPException(status_code=404, detail="One or more medicines are unavailable")
        qty = max(1, int(entry.get("quantity", 1)))
        if inv.stock_quantity < qty:
            raise HTTPException(status_code=400, detail=f"Insufficient stock for {inv.medicine_name}")
        if inv.requires_prescription:
            requires_rx = True
        line_items.append(
            {
                "inventory_id": inv.id,
                "medicine_name": inv.medicine_name,
                "strength": inv.strength,
                "unit_price": inv.unit_price,
                "quantity": qty,
                "requires_prescription": inv.requires_prescription,
            }
        )
        total += inv.unit_price * qty

    # BACKEND RX GUARD: Prescription-restricted medicines require a valid prescription reference!
    if requires_rx and not payload.prescription_id:
        raise HTTPException(
            status_code=400,
            detail="Prescription verification required: attach a valid prescription_id for Rx-restricted medicines.",
        )

    order_num = f"ORD-{uuid.uuid4().hex[:6].upper()}"
    charge = payment_adapter.charge(
        amount=total,
        method=payload.payment_method,
        description=f"MEDth My Store Order {order_num}",
    )

    order = PharmacyOrder(
        order_number=order_num,
        patient_id=auth.patient_id,
        pharmacy_id=payload.pharmacy_id,
        prescription_id=payload.prescription_id,
        items_json=json.dumps(line_items),
        total_amount=round(total, 2),
        payment_method=payload.payment_method,
        payment_status=charge["status"],
        requires_rx_verification=requires_rx,
        rx_verified_status="pending" if requires_rx else "not_required",
        order_status="Confirmed",
        delivery_address=payload.delivery_address,
    )
    db.add(order)
    db.flush()

    db.add(
        Payment(
            reference_type="pharmacy_order",
            reference_id=order.id,
            pharmacy_id=payload.pharmacy_id,
            patient_id=auth.patient_id,
            amount=order.total_amount,
            method=payload.payment_method,
            status=order.payment_status,
            is_simulated=charge["is_simulated"],
            provider=charge["provider"],
            description=charge["description"],
            receipt_number=f"PHREC-{uuid.uuid4().hex[:8].upper()}",
        )
    )
    # Reserve stock
    for li in line_items:
        inv = db.query(PharmacyInventory).filter(PharmacyInventory.id == li["inventory_id"]).first()
        if inv:
            inv.stock_quantity = max(0, inv.stock_quantity - li["quantity"])

    db.commit()
    return {
        "id": order.id,
        "order_number": order.order_number,
        "total_amount": order.total_amount,
        "requires_rx_verification": requires_rx,
        "rx_verified_status": order.rx_verified_status,
        "payment_status": order.payment_status,
        "is_simulated_payment": charge["is_simulated"],
    }


@router.get("/orders")
def list_orders(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    q = db.query(PharmacyOrder, Pharmacy, Patient).join(
        Pharmacy, PharmacyOrder.pharmacy_id == Pharmacy.id
    ).join(Patient, PharmacyOrder.patient_id == Patient.id)
    if auth.role == "patient":
        q = q.filter(PharmacyOrder.patient_id == auth.patient_id)
    elif auth.role == "pharmacist":
        q = q.filter(PharmacyOrder.pharmacy_id == auth.pharmacy_id)
    elif auth.role not in ("platform_admin", "developer_ops"):
        raise HTTPException(status_code=403, detail="Unauthorized")
    rows = q.order_by(PharmacyOrder.created_at.desc()).all()
    return [
        {
            "id": o.id,
            "order_number": o.order_number,
            "pharmacy_name": ph.name,
            "patient_name": pat.full_name,
            "items": json.loads(o.items_json or "[]"),
            "total_amount": o.total_amount,
            "payment_method": o.payment_method,
            "payment_status": o.payment_status,
            "requires_rx_verification": o.requires_rx_verification,
            "rx_verified_status": o.rx_verified_status,
            "order_status": o.order_status,
            "delivery_address": o.delivery_address,
            "prescription_id": o.prescription_id,
            "created_at": o.created_at.isoformat(),
        }
        for o, ph, pat in rows
    ]


@router.patch("/orders/{order_id}")
def update_order_status(
    order_id: str,
    payload: OrderStatusUpdate,
    auth: AuthContext = Depends(require_roles("pharmacist")),
    db: Session = Depends(get_db),
):
    order = db.query(PharmacyOrder).filter(
        PharmacyOrder.id == order_id, PharmacyOrder.pharmacy_id == auth.pharmacy_id
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if payload.rx_verified_status:
        if payload.rx_verified_status not in {"verified", "rejected"}:
            raise HTTPException(status_code=400, detail="rx_verified_status must be verified or rejected")
        order.rx_verified_status = payload.rx_verified_status
        order.rx_verified_by_user_id = auth.user.id

    if payload.order_status:
        valid = {"Confirmed", "Processing", "Dispatched", "Delivered", "Cancelled"}
        if payload.order_status not in valid:
            raise HTTPException(status_code=400, detail="Invalid order status")
        # Server-side enforcement: cannot dispatch/deliver unverified Rx order
        if payload.order_status in {"Dispatched", "Delivered"} and order.requires_rx_verification and order.rx_verified_status != "verified":
            raise HTTPException(
                status_code=400,
                detail="Cannot dispatch or deliver prescription-restricted order before pharmacist verification.",
            )
        order.order_status = payload.order_status
        if payload.order_status == "Delivered":
            order.received_confirmed_at = utcnow()
            # Automatically flip matching prescribed meds to received to start adherence tracking
            for li in json.loads(order.items_json or "[]"):
                med = db.query(Medication).filter(
                    Medication.patient_id == order.patient_id,
                    Medication.medicine_name.ilike(f"%{li.get('medicine_name', '')}%"),
                    Medication.received_status == "pending_purchase",
                ).first()
                if med:
                    med.received_status = "received"
                    med.received_at = utcnow()

    pat = db.query(Patient).filter(Patient.id == order.patient_id).first()
    if pat:
        db.add(
            Notification(
                user_id=pat.user_id,
                category="pharmacy",
                title=f"Order {order.order_number}: {order.order_status}",
                message=f"Rx Status: {order.rx_verified_status}.",
                action_route="/pharmacy",
            )
        )
    db.commit()
    return {
        "id": order.id,
        "order_status": order.order_status,
        "rx_verified_status": order.rx_verified_status,
    }
