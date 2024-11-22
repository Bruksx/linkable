from accounts.models import User



def handle_charge_succeeded(event_data):
    user = User.objects.filter(stripe_customer_id=event_data["customer"]).first()
    print(user)
    user.add_subscription_items()
