import stripe as stripe_module
from config import settings


stripe_module.api_key = settings.STRIPE_SECRET_KEY
stripe = stripe_module