from core.enums import BaseEnum


class SearchStatus(BaseEnum):
    IN_PROGRESS = "In Progress"
    BUILT = "Built"
    CANCELLED = "Cancelled"


class LinkFinderStatus(BaseEnum):
    READY = "ready"
    PENDING = "pending"


class BacklinkStatus(BaseEnum):
    IN_PROGRESS = "In Progress"
    BUILT = "Built"
    CANCELLED = "Cancelled"