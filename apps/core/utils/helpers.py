from django.utils.timezone import is_naive, make_aware
import datetime
from django.db.models import Field


def get_ordering_from_request(*, sort_dict:dict, request, default_order=[]):
    """
    Extracts and formats sorting parameters from a request's query parameters
    based on a provided dictionary of allowed fields.

    Args:
        sort_dict (dict): A mapping of allowed query parameters to model field names.
                          Example: {"price": "price", "created": "created_at"}
        request (HttpRequest): The incoming HTTP request with potential GET parameters
                               like ?price=asc&created=desc.

    Returns:
        list: A list of field names with ordering prefixes suitable for Django's `.order_by()` method.
              Example: ["-created_at", "price"]
    """
    sort_value = {
        "asc": "",
        "desc": "-"
    }
    sort_list = []
    for i in request.GET:
        if sort_dict.get(i):
            field_name = sort_dict[i]
            order = sort_value.get(request.GET.get(i))
            if order != None:
                sort_list.append(f"{order}{field_name}")
    if sort_list:
        return sort_list + default_order
    return default_order


def format_datetime_to_iso_z(dt: datetime.datetime) -> str:
    if is_naive(dt):
        from django.utils.timezone import utc
        dt = make_aware(dt, utc)
    return dt.astimezone(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')


def patch_item(item, data, save=False):
    model_fields = {f.name for f in item._meta.get_fields() if isinstance(f, Field)}
    for key, value in data.items():
        if key in model_fields:
            setattr(item, key, value)
    if save:
        item.save()
    return item