from accounts.models import User, Transaction, UserPlan
from accounts.enums import PlanStatus
from backlinks.models import Backlink
from backlinks.enums import BacklinkStatus
from django.db import transaction
from core.services.stripe import stripe
from django_q.tasks import async_task
from datetime import datetime, timezone


def handle_charge_succeeded(event_data):
    user = User.objects.filter(stripe_customer_id=event_data["customer"]).first()
    if user:
        sub = user.get_stripe_subscription()
        user_plan = UserPlan(
                user=user,
                plan=user.plan,
                type=UserPlan.PlanType.RENEW.value,
                next_billing_date=datetime.fromtimestamp(sub.current_period_end, tz=timezone.utc),
        )
        
        user_plan.save()
        async_task(user.add_subscription_items)


def handle_subscription_charge_failed(event_data):
    user = User.objects.filter(stripe_customer_id=event_data["customer"]).first()
    user.plan_status = PlanStatus.FAILED.value
    user.clear_unused_sub_items()
    user.save()


@transaction.atomic()
def handle_payment_for_backlink(event_data, metadata):
    backlink = Backlink.objects.filter(uid=metadata["backlink_uid"]).first()
    if backlink:
        backlink.status = BacklinkStatus.PAID.value
        backlink.save()
        stripe.PaymentLink.modify(
            backlink.payment_link_id,
            active=False,
            stripe_account=backlink.accepted_by.stripe_account_id,
        )
        invoice_url = event_data["charges"]["data"][0]["receipt_url"]
        """stripe.Transfer.create(
            amount=int(backlink.price * 100),
            currency="usd",
            destination=backlink.accepted_by.stripe_account_id,
        )"""
        payer_transaction = Transaction(
            user=backlink.user,
            amount=backlink.price,
            type=Transaction.TypeEnum.SENT.value,
            invoice_url=invoice_url,
            backlink=backlink,
            order_id=Transaction.get_new_order_id()
        )
        payer_transaction.save()
        receiver_transaction = Transaction(
            user=backlink.accepted_by,
            amount=backlink.price,
            type=Transaction.TypeEnum.RECEIVED.value,
            invoice_url=invoice_url,
            backlink=backlink,
            order_id=Transaction.get_new_order_id(),
        )
        receiver_transaction.save()
        return True


def handle_account_update(event):
    if capability_has_changed(event):
        account_id = event["account"]
        user = User.objects.filter(stripe_account_id=account_id).first()
        user.stripe_has_capabilities = True
        user.save()


def handle_person_created(event):
    account_id = event["account"]
    user = User.objects.filter(stripe_account_id=account_id).first()
    user.stripe_person_created = True
    user.save()


def capability_has_changed(event):
    capabilities = event["data"]["object"]["capabilities"]
    if capabilities["card_payments"] == "active" and capabilities["transfers"] == "active":
        previous_attributes = event["data"]["previous_attributes"]
        previous_capabilities = previous_attributes["capabilities"]
        if previous_capabilities["card_payments"] != "active" and previous_capabilities["transfers"] != "active":
            return True