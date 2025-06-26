def filter_link_i_can_build_orders(request):
    sort_dict = {
        "sort_status": "status",
        "sort_price": "price",
        "sort_restrictions": "restrictions",
        "sort_type": "type"
    }
    sort_value = {
        "asc": "",
        "desc": "-"
    }
    sort_list = []
    for i in request.GET:
        if sort_dict.get(i):
            field_name = sort_dict[i]
            order = sort_value.get(request.GET.get(i))
            sort_list.append(f"{order}{field_name}")
    return sort_list


def filter_link_request_orders(request):
    sort_dict = {
        "sort_state": "state",
        "sort_price": "link_i_can_buil__price",
        "sort_type": "link_i_can_build__type",
    }
    sort_value = {
        "asc": "",
        "desc": "-"
    }
    sort_list = []
    for i in request.GET:
        if sort_dict.get(i):
            field_name = sort_dict[i]
            order = sort_value.get(request.GET.get(i))
            sort_list.append(f"{order}{field_name}")
    return sort_list