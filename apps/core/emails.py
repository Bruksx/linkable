from django.core.mail import send_mail
from django.template.loader import render_to_string


def send_verification_code(otp, receiver_email, first_name):
    context = {
        "code": otp,
        "first_name": first_name,
    }
    plain_text = render_to_string("emails/text/verification_code.txt", context)
    html = render_to_string("emails/html/verification_code.html", context)
    send_mail(
        "Link-able",
        plain_text,
        "info@link-able.com",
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
            "info@link-able.com",
            [user.email,],
            html_message=html
        )