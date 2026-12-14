"""Single source of truth for zero-cost/test-mode subscription entitlements."""
from datetime import datetime,timezone,timedelta
from .main import Subscription

# Defaults are explicit and server-enforced; no payment processing occurs here.
# The free tier stays usable; the paid tiers offer longer sessions and more mocks.
LIMITS={
 'free':{'practice_questions':20,'mock_questions':20,'mocks_per_day':2,'tutor_per_day':5},
 'premium':{'practice_questions':60,'mock_questions':60,'mocks_per_day':5,'tutor_per_day':30},
 'pro':{'practice_questions':100,'mock_questions':100,'mocks_per_day':15,'tutor_per_day':80}
}
IST=timezone(timedelta(hours=5,minutes=30))
def day_start_utc():
    return datetime.now(IST).replace(hour=0,minute=0,second=0,microsecond=0).astimezone(timezone.utc).replace(tzinfo=None)
def active_plan(db,user_id):
    from .live_billing import mode,active_order,has_live_history
    live=active_order(db,user_id)
    if live:return live.plan
    if mode()=='live' or has_live_history(db,user_id):return 'free'
    s=db.query(Subscription).filter_by(user_id=user_id).first()
    if s and s.plan in LIMITS and s.status=='active' and s.expires_at and s.expires_at>datetime.utcnow():return s.plan
    return 'free'
def limits_for(db,user_id):return dict(LIMITS[active_plan(db,user_id)])
