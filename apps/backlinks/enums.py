from core.enums import BaseEnum


class SearchStatus(BaseEnum):
    IN_PROGRESS = "In Progress"
    BUILT = "Built"
    CANCELLED = "Cancelled"