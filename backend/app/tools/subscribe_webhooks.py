"""Subscribe connected Instagram accounts to comment and message webhooks."""
from sqlalchemy import select

from app import instagram
from app.db import SessionLocal
from app.models import SocialAccount
from app.security import decrypt


def main() -> None:
    db = SessionLocal()
    try:
        accounts = db.scalars(
            select(SocialAccount)
            .where(SocialAccount.channel == "instagram")
            .order_by(SocialAccount.username)
        ).all()
        for account in accounts:
            try:
                token = decrypt(account.access_token_enc)
                instagram.subscribe_account(account.external_id, token)
                print(f"{account.username}: ok")
            except instagram.InstagramError as e:
                print(f"{account.username}: {e}")
            except Exception as e:
                print(f"{account.username}: failed ({type(e).__name__})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
