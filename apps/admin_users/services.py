from core.emails import send_passoword_reset_email
from accounts.models import User

def send_bulk_password_reset_emails(users:list[User]):
    for user in users:
        send_passoword_reset_email(user)