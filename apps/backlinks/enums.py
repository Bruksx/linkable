from core.enums import BaseEnum


class SearchStatus(BaseEnum):
    IN_PROGRESS = "In Progress"
    BUILT = "Built"
    CANCELLED = "Cancelled"
    READY = "Ready"
    FAILED = "Failed"


class LinkFinderStatus(BaseEnum):
    READY = "ready"
    PENDING = "pending"
    FAILED = "failed"


class BacklinkStatus(BaseEnum):
    REQUESTED = "Requested"
    IN_PROGRESS = "In Progress"
    BUILT = "Built"
    CANCELLED = "Cancelled"
    PAID = "Paid"
    LINK_NOT_FOUND = "Link Not Found"
    LIVE = "Live"
    CHECK_NOT_RUN = "Check Not Run"


class LinkType(BaseEnum):
    LINK_INSERT = "Link inserts only"
    GUEST_POST = "Guest posts only"
    BOTH_TYPES = "Both types"


class SearchType(BaseEnum):
    INTERESTED = "interested"
    NOT_INTERESTED = "not interested"
    OPPORTUNITIES = "opportunities"


class CartTypes(BaseEnum):
    ALL_RESULTS = "all results"
    IN_CART = "in cart"
    HIDE_IN_CART = "hide in cart"


class ExistingBacklinkTypes(BaseEnum):
    ALL_RESULTS = "all results"
    BACKLINK_SAME_DOMAIN = "backlink same domain"
    BACKLINK_SAME_PAGE = "backlink same page"
    HIDE_SAME_DOMAIN = "hide same domain"
    HIDE_SAME_PAGE = "hide same page"


class WebsiteState(BaseEnum):
    CONTACT_SALES = "Contact Sales"
    ACTIVATED = "Activated"
    INELIGIBLE = "Ineligible"
    PENDING = "Pending"


class AISearchState(BaseEnum):
    SAVED = "saved"
    HIDDEN = "hidden"


class SearchResultActivityEnum(BaseEnum):
    SHOW_ALL = "show all"
    EDITED_OPPORTUNITIES = "edited opportunities"
    WITH_COMMENTS = "with comments"