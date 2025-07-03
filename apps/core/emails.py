from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone
from admin_users.models import Support, SupportAttatchment
from config.settings import MEDIA_URL, FRONTEND_BASEURL, SECRET_KEY
import requests
import os
from accounts.models import User
import jwt
from backlinks.models import Collaborator


def send_verification_code(otp, receiver_email, first_name):
    context = {
        "code": otp,
        "first_name": first_name,
    }
    plain_text = render_to_string("emails/text/verification_code.txt", context)
    html = render_to_string("emails/html/verification_code.html", context)
    send_mail(
        "Your Link-able Verification Code",
        plain_text,
        "no-reply@link-able.com",
        [receiver_email],
        html_message=html,
    )


def send_passoword_reset_email(user: User):
    payload = {
        "user_id": user.id,
        "timestamp": str(timezone.now()),
    }
    token = jwt.encode(payload, SECRET_KEY)
    reset_url = f"{FRONTEND_BASEURL}reset-password?token={token}"
    context = {
        "reset_url": reset_url,
        "user": user,
    }
    plain_text = render_to_string("emails/text/password_reset.txt", context)
    html = render_to_string("emails/html/password_reset.html", context)
    send_mail(
        "Reset your password",
        plain_text,
        "no-reply@link-able.com",
        [user.email,],
        html_message=html
    )


def send_support_email(support: Support):
    attachments = SupportAttatchment.objects.filter(support=support)
    context = {
        "support": support,
    }
    plain_text = render_to_string("emails/text/support.txt", context)
    html = render_to_string("emails/html/support.html", context)
    mail = EmailMultiAlternatives(
        "Support",
        plain_text,
        "no-reply@link-able.com",
        ["support@link-able.com"]
    )
    mail.attach_alternative(html, "text/html")
    for attachment in attachments:
        attachment = download_attachment(attachment)
        mail.attach_file(attachment.name)
        os.remove(attachment.name)
    mail.send()


def download_attachment(attachment: SupportAttatchment):
    url = f"{MEDIA_URL}{attachment.file.name}"
    response = requests.get(url)
    save_path = str(attachment.uid)
    if response.status_code == 200:
        with open(save_path, 'wb') as file:
            for chunk in response.iter_content(chunk_size=8192):
                file.write(chunk)
            return file


def send_collaboration_email(collaborator:Collaborator):
    context = {
        "collaborator": collaborator,
        "url": f"{FRONTEND_BASEURL}register?email={collaborator.email}"
    }
    print(context["url"])
    plain_text = render_to_string("emails/text/collab-invitation.txt", context)
    html = render_to_string("emails/html/collab-invitation.html", context)
    send_mail(
        "Join a backlink search ",
        plain_text,
        "no-reply@link-able.com",
        [collaborator.email,],
        html_message=html
    )