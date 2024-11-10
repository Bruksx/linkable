from core.enums import BaseEnum

class TypeChoice(BaseEnum):
    ADMIN = "admin"
    AUTHOR = "author"
    USER = "user"


class PlanStatus(BaseEnum):
    ACTIVE = "active"
    PENDING = "pending"
    INACTIVE = "inactive"