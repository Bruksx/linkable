from accounts.models import User, Transaction
from accounts.enums import PlanStatus
from backlinks.models import Backlink
from django.db import transaction
from core.services.stripe import stripe


def handle_charge_succeeded(event_data):
    user = User.objects.filter(stripe_customer_id=event_data["customer"]).first()
    user.add_subscription_items()


def handle_subscription_charge_failed(event_data):
    user = User.objects.filter(stripe_customer_id=event_data["customer"]).first()
    user.plan_status = PlanStatus.FAILED.value
    user.save()

@transaction.atomic()
def handle_payment_for_backlink(event_data, metadata):
    backlink = Backlink.objects.filter(uid=metadata["backlink_uid"]).first()
    invoice_url = event_data["charges"]["data"][0]["receipt_url"]
    stripe.Transfer.create(
        amount=int(backlink.price * 100),
        currency="usd",
        destination=backlink.accepted_by.stripe_account_id,
    )
    payer_transaction = Transaction(
        user=backlink.user,
        amount=backlink.price,
        type=Transaction.TypeEnum.SENT.value,
        invoice_url=invoice_url,
        backlink=backlink
    )
    payer_transaction.save()
    receiver_transaction = Transaction(
        user=backlink.accepted_by,
        amount=backlink.price,
        type=Transaction.TypeEnum.RECEIVED.value,
        invoice_url=invoice_url,
        backlink=backlink
    )
    receiver_transaction.save()
    return True