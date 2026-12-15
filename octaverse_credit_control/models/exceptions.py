from odoo.exceptions import UserError


class CreditControlBlocked(UserError):
    """Raised when a credit-control policy blocks an action server-side."""
