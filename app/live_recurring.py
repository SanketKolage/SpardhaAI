"""Live Razorpay monthly subscriptions, isolated from all test billing state."""
import hashlib
import hmac
import os
import re
import time
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.exc import IntegrityError

from .main import Base, User, Subscription, app, current_user, db_session, ensure_schema, PRICES

SUB_ID = re.compile(r"^sub_[A-Za-z0-9]{1,120}$")
PAY_ID = re.compile(r"^pay_[A-Za-z0-9]{1,120}$")
OPEN = ("created", "authenticated", "active", "pending", "halted", "paused")
PAID_WINDOW = ("created", "authenticated", "active", "pending", "halted", "paused", "cancelled", "completed", "expired")


class LiveAgreement(Base):
    __tablename__ = "live_recurring_agreements"
    id = Column(String(150), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    plan = Column(String(20), nullable=False)
    provider_plan = Column(String(150), nullable=False)
    policy_version = Column(String(40), nullable=False)
    accepted_at = Column(DateTime, nullable=False)
    status = Column(String(30), nullable=False)
    cancel_at_period_end = Column(Boolean, nullable=False, default=False)
    last_cycle_end = Column(DateTime)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class LiveCharge(Base):
    __tablename__ = "live_recurring_charges"
    payment_id = Column(String(150), primary_key=True)
    agreement_id = Column(String(150), ForeignKey("live_recurring_agreements.id"), nullable=False, index=True)
    cycle_end = Column(DateTime, nullable=False)
    amount = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


ensure_schema(additive_group=(LiveAgreement.__tablename__, LiveCharge.__tablename__))


def provider_plan_id(plan):
    return os.getenv(f"RAZORPAY_LIVE_{plan.upper()}_PLAN_ID", "").strip()


def configured_plan_id(plan):
    value = provider_plan_id(plan)
    return bool(re.fullmatch(r"plan_[A-Za-z0-9]{1,120}", value))


def agreement_for(db, sid):
    return db.query(LiveAgreement).filter_by(id=sid).with_for_update().first()


def active_agreement(db, uid, now=None):
    from .live_billing import mode
    if mode() != "live":
        return None
    now = now or datetime.utcnow()
    return (db.query(LiveAgreement)
            .filter(LiveAgreement.user_id == uid, LiveAgreement.status.in_(PAID_WINDOW), LiveAgreement.last_cycle_end > now)
            .order_by(LiveAgreement.last_cycle_end.desc()).first())


def subscription_history(db, uid):
    rows = db.query(LiveAgreement).filter_by(user_id=uid).order_by(LiveAgreement.created_at.desc()).limit(50).all()
    return [{"subscription_id": x.id, "plan": x.plan, "status": x.status,
             "cancel_at_period_end": x.cancel_at_period_end,
             "access_until": x.last_cycle_end.isoformat() + "Z" if x.last_cycle_end else None,
             "created_at": x.created_at.isoformat() + "Z"} for x in rows]


class SubscribeInput(BaseModel):
    plan: str
    accepted_terms: bool = False
    policy_version: str = Field(max_length=40)


class VerifyInput(BaseModel):
    payment_id: str = Field(pattern=r"^pay_[A-Za-z0-9]{1,120}$")
    subscription_id: str = Field(pattern=r"^sub_[A-Za-z0-9]{1,120}$")
    signature: str = Field(pattern=r"^[a-fA-F0-9]{64}$")


def validate_provider_plan(plan):
    from .live_billing import provider
    pid = provider_plan_id(plan)
    if not configured_plan_id(plan):
        raise HTTPException(503, f"Live monthly {plan} plan is not configured")
    data = provider("plans/" + pid)
    item = data.get("item") if isinstance(data, dict) else None
    if (data.get("id") != pid or data.get("period") != "monthly" or data.get("interval") != 1
            or not isinstance(item, dict) or item.get("amount") != PRICES[plan]
            or item.get("currency") != "INR"):
        raise HTTPException(409, "Configured Razorpay plan must be monthly and match the advertised INR price")
    return pid


@app.get("/api/billing/live/recurring")
def live_recurring_status(u=Depends(current_user), db=Depends(db_session)):
    from .live_billing import mode
    agreements = db.query(LiveAgreement).filter_by(user_id=u.id).order_by(LiveAgreement.created_at.desc()).limit(20).all()
    available = {p: configured_plan_id(p) for p in PRICES}
    return {"mode": mode(), "available": available,
            "agreements": [{"id": a.id, "plan": a.plan, "status": a.status,
                            "cancel_at_period_end": a.cancel_at_period_end,
                            "access_until": a.last_cycle_end.isoformat() + "Z" if a.last_cycle_end else None}
                           for a in agreements],
            "charges": [{"payment_id": c.payment_id, "subscription_id": c.agreement_id,
                         "amount": c.amount, "access_until": c.cycle_end.isoformat() + "Z"}
                        for c in (db.query(LiveCharge).join(LiveAgreement, LiveCharge.agreement_id == LiveAgreement.id)
                                  .filter(LiveAgreement.user_id == u.id).order_by(LiveCharge.created_at.desc()).limit(50).all())]}


@app.post("/api/billing/live/recurring")
def create_live_recurring(v: SubscribeInput, u=Depends(current_user), db=Depends(db_session)):
    from .live_billing import mode, gates, provider, active_order, POLICY_VERSION
    from .accounts import AccountVerification
    if mode() != "live":
        raise HTTPException(403, "Live recurring checkout is unavailable while payment mode is test")
    if v.plan not in PRICES:
        raise HTTPException(422, "Invalid plan")
    if not v.accepted_terms or v.policy_version != POLICY_VERSION:
        raise HTTPException(422, "Accept the current service and recurring payment terms first")
    if not gates(db)["ready"]:
        raise HTTPException(503, "Live checkout is not open")
    if not db.get(AccountVerification, u.id):
        raise HTTPException(403, "Verify your email before subscribing")

    db.query(User).filter_by(id=u.id).with_for_update().one()
    now = datetime.utcnow()
    legacy = active_order(db, u.id, now)
    if legacy:
        raise HTTPException(409, "Your existing prepaid access must end before starting a recurring subscription")
    open_agreement = (db.query(LiveAgreement).filter(LiveAgreement.user_id == u.id, LiveAgreement.status.in_(OPEN))
                      .order_by(LiveAgreement.created_at.desc()).first())
    if open_agreement:
        if open_agreement.plan != v.plan:
            raise HTTPException(409, "A recurring subscription is already active or awaiting payment")
        return {"subscription_id": open_agreement.id, "key_id": os.environ["RAZORPAY_LIVE_KEY_ID"],
                "plan": open_agreement.plan, "mode": "live"}

    plan_id = validate_provider_plan(v.plan)
    try:
        total_count = int(os.getenv("LIVE_SUBSCRIPTION_TOTAL_COUNT", "120"))
    except ValueError:
        raise HTTPException(503, "LIVE_SUBSCRIPTION_TOTAL_COUNT must be a positive integer")
    if not 1 <= total_count <= 120:
        raise HTTPException(503, "LIVE_SUBSCRIPTION_TOTAL_COUNT must be between 1 and 120")
    data = provider("subscriptions", {"plan_id": plan_id, "total_count": total_count,
                                       "quantity": 1, "customer_notify": True, "expire_by": int(time.time()) + 1800,
                                       "notes": {"product": "mentrix_monthly", "user_id": str(u.id), "plan": v.plan}})
    sid = data.get("id", "")
    if not SUB_ID.fullmatch(sid) or data.get("plan_id") != plan_id or data.get("status") != "created":
        raise HTTPException(502, "Unexpected Razorpay subscription response")
    db.add(LiveAgreement(id=sid, user_id=u.id, plan=v.plan, provider_plan=plan_id, status="created",
                         policy_version=v.policy_version, accepted_at=datetime.utcnow()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Subscription was already created; refresh billing status")
    return {"subscription_id": sid, "key_id": os.environ["RAZORPAY_LIVE_KEY_ID"], "plan": v.plan, "mode": "live"}


@app.post("/api/billing/live/recurring/verify")
def verify_live_recurring(v: VerifyInput, u=Depends(current_user), db=Depends(db_session)):
    from .live_billing import mode, configured, provider
    if mode() != "live" or not configured():
        raise HTTPException(503, "Live subscription verification is unavailable")
    agreement = db.query(LiveAgreement).filter_by(id=v.subscription_id, user_id=u.id).first()
    if not agreement:
        raise HTTPException(404, "Subscription not found")
    expected = hmac.new(os.environ["RAZORPAY_LIVE_KEY_SECRET"].encode(),
                        f"{v.payment_id}|{v.subscription_id}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, v.signature):
        raise HTTPException(400, "Invalid Razorpay subscription signature")
    sub = provider("subscriptions/" + agreement.id)
    payment = provider("payments/" + v.payment_id)
    if sub.get("id") != agreement.id or sub.get("plan_id") != agreement.provider_plan or payment.get("id") != v.payment_id:
        raise HTTPException(409, "Razorpay subscription or payment does not match")
    # Activation is webhook/charge-ledger driven; never grant from browser callback.
    return {"verified": True, "status": sub.get("status"), "notice": "Payment authorization verified; access updates after Razorpay confirms a captured monthly charge."}


@app.post("/api/billing/live/recurring/{sid}/cancel")
def cancel_live_recurring(sid: str, u=Depends(current_user), db=Depends(db_session)):
    from .live_billing import mode, provider
    if mode() != "live":
        raise HTTPException(403, "Live subscription cancellation is unavailable in test mode")
    if not SUB_ID.fullmatch(sid):
        raise HTTPException(404, "Subscription not found")
    agreement = db.query(LiveAgreement).filter_by(id=sid, user_id=u.id).with_for_update().first()
    if not agreement:
        raise HTTPException(404, "Subscription not found")
    if agreement.status in ("cancelled", "completed", "expired"):
        return {"status": agreement.status, "access_until": agreement.last_cycle_end.isoformat() + "Z" if agreement.last_cycle_end else None}
    result = provider("subscriptions/" + sid + "/cancel", {"cancel_at_cycle_end": True})
    if result.get("id") != sid:
        raise HTTPException(502, "Razorpay cancellation could not be confirmed")
    agreement.cancel_at_period_end = True
    # Razorpay may keep the current state active until the period-end cancellation executes.
    agreement.status = result.get("status", agreement.status)
    db.commit()
    return {"status": agreement.status, "cancel_at_period_end": True,
            "access_until": agreement.last_cycle_end.isoformat() + "Z" if agreement.last_cycle_end else None,
            "notice": "Renewal cancellation requested; current paid access remains until its recorded expiry."}


def reconcile_live_recurring(db, event):
    from .live_billing import mode, provider
    if mode() != "live":
        raise HTTPException(403, "Live subscription event received outside live mode")
    payload = event.get("payload")
    subscription_payload = payload.get("subscription") if isinstance(payload, dict) else None
    if not isinstance(subscription_payload, dict) or not isinstance(subscription_payload.get("entity"), dict):
        raise HTTPException(400, "Invalid subscription event payload")
    entity = payload["subscription"]["entity"]
    sid = entity.get("id", "")
    if not SUB_ID.fullmatch(sid):
        raise HTTPException(400, "Invalid Razorpay subscription ID")
    agreement = agreement_for(db, sid)
    if not agreement:
        return {"received": True, "ignored": True}
    actual = provider("subscriptions/" + sid)
    if actual.get("id") != sid or actual.get("plan_id") != agreement.provider_plan:
        raise HTTPException(409, "Razorpay subscription mismatch")
    status = actual.get("status")
    if status not in (*OPEN, "cancelled", "completed", "expired"):
        raise HTTPException(409, "Unexpected Razorpay subscription state")
    agreement.status = status
    if event.get("event") != "subscription.charged":
        return {"received": True}

    payment_payload = payload.get("payment")
    payment_entity = payment_payload.get("entity") if isinstance(payment_payload, dict) else None
    pid = payment_entity.get("id", "") if isinstance(payment_entity, dict) else ""
    if not PAY_ID.fullmatch(pid):
        raise HTTPException(400, "Invalid recurring payment ID")
    if db.get(LiveCharge, pid):
        return {"received": True, "duplicate": True}
    payment = provider("payments/" + pid)
    expected_amount = PRICES[agreement.plan]
    if (payment.get("id") != pid or payment.get("status") != "captured" or payment.get("currency") != "INR"
            or payment.get("amount") != expected_amount or payment.get("subscription_id") != sid):
        raise HTTPException(409, "Captured recurring payment could not be verified")
    cycle_end = entity.get("current_end")
    if not isinstance(cycle_end, int) or cycle_end <= 0 or cycle_end > int(time.time()) + 62 * 86400:
        raise HTTPException(400, "Invalid subscription cycle end")
    expires = datetime.fromtimestamp(cycle_end, timezone.utc).replace(tzinfo=None)
    db.add(LiveCharge(payment_id=pid, agreement_id=sid, cycle_end=expires, amount=payment["amount"]))
    if agreement.last_cycle_end and expires <= agreement.last_cycle_end:
        return {"received": True}
    agreement.last_cycle_end = expires
    from .privacy import ClosedAccount
    subscription = db.query(Subscription).filter_by(user_id=agreement.user_id).with_for_update().first()
    if not subscription:
        raise HTTPException(409, "Account entitlement missing")
    if not db.get(ClosedAccount, agreement.user_id) and expires > datetime.utcnow() and (not subscription.expires_at or expires > subscription.expires_at):
        subscription.plan = agreement.plan
        subscription.status = "active"
        subscription.expires_at = expires
        subscription.razorpay_order_id = None
        subscription.razorpay_payment_id = pid
    return {"received": True}


def cancel_open_agreements(db, uid):
    """Stop future charges immediately before user account closure."""
    # Use the live merchant credentials even if the application mode was
    # accidentally switched; closing an account must not leave live renewals.
    from .live_billing import provider
    rows = db.query(LiveAgreement).filter(LiveAgreement.user_id == uid, LiveAgreement.status.in_(OPEN)).with_for_update().all()
    for agreement in rows:
        result = provider("subscriptions/" + agreement.id + "/cancel", {"cancel_at_cycle_end": False})
        if result.get("id") != agreement.id:
            raise HTTPException(502, "Could not cancel recurring subscription; account closure was not completed")
        agreement.status = result.get("status", "cancelled")
        agreement.cancel_at_period_end = False
