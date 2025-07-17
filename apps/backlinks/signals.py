from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Site

@receiver(post_save, sender=Site)
def site_pre_save(sender, instance: Site, created, **kwargs):
    if instance.domain:
        if not instance.is_active:
            instance.status_text = "Plan Limit Reached"
        else:
            instance.status_text = instance.domain.status