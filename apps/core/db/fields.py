from django.core.exceptions import ValidationError
from django.db import models
import re


DOMAIN_URL_REGEX = (
    r'^(?:http(s)?://)?'  # Optional scheme (http or https)
    r'(?:(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,6}'  # Domain name
    r'|localhost)'  # Allow 'localhost'
    r'(?::\d{1,5})?'  # Optional port
    r'(?:/[^/#?]*)*'  # Optional path
    r'(?:\?[^\s#]*)?'  # Optional query
    r'(?:#[^\s]*)?$'  # Optional fragment
)

def validate_domain(value):
    """
    Validate the given domain name using a regex pattern.
    """
    if not re.match(DOMAIN_URL_REGEX, value):
        raise ValidationError(f"'{value}' is not a valid domain.")

class DomainField(models.CharField):
    """
    Custom model field for validating domain names.
    """
    default_validators = [validate_domain]
    
    def __init__(self, *args, **kwargs):
        kwargs.setdefault('max_length', 256)
        super().__init__(*args, **kwargs)
    
    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if kwargs.get('max_length') == 256:
            del kwargs['max_length']
        return name, path, args, kwargs
