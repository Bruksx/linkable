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
            if order:
                sort_list.append(f"{order}{field_name}")
    return sort_list