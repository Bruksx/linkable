from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from admin_users.models import Support, SupportAttatchment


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


def send_passoword_reset_email(user, reset_url):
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
    #attachments = SupportAttatchment.objects.filter(support=support)
    context = {
        "support": support,
    }
    plain_text = render_to_string("emails/text/support.txt", context)
    html = render_to_string("emails/html/support.html", context)
    send_mail(
        "Support",
        plain_text,
        "no-reply@link-able.com",
        ["contact@link-able.com"],
        html_message=html,
    )
    """mail = EmailMultiAlternatives(
        "Support",
        plain_text,
        "no-reply@link-able.com",
    )
    for i in attachments:
        url = """

    """mail = EmailMultiAlternatives(
        "Support",
        plain_text,
        "no-reply@link-able.com",
    )
    mail.attach_alternative(html, "text/html")"""
