"""Run only from trusted server shell after independently verifying account ownership."""
import argparse
from app.main import SessionLocal, User

def main():
    p=argparse.ArgumentParser(); p.add_argument('email'); p.add_argument('--verified-owner',action='store_true',required=True); a=p.parse_args()
    with SessionLocal() as db:
        u=db.query(User).filter_by(email=a.email.strip().lower()).one(); u.is_admin=True; db.commit()
    print('Administrator granted.')
if __name__=='__main__': main()
