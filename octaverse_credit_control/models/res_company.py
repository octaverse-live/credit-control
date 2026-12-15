from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    # --- Credit limits & holds (master switch = native account_use_credit_limit)
    credit_block_sale = fields.Boolean(
        "Block Sales Order Confirmation",
        help="Block confirming a sales order that would take the customer over "
        "its credit limit (or while it has overdue invoices, see hold days).")
    credit_block_delivery = fields.Boolean(
        "Block Delivery Validation",
        help="Block validating outgoing deliveries for customers over limit. "
        "Requires the Credit Control - Inventory bridge module.")
    credit_block_invoice = fields.Boolean(
        "Block Invoice Posting",
        help="Block posting customer invoices that take the customer over limit.")
    credit_overdue_hold_days = fields.Integer(
        "Overdue Hold (days)",
        help="Block the selected actions when any invoice is overdue by more "
        "than this many days, even under the limit. 0 disables the check.")
    credit_include_draft_invoices = fields.Boolean(
        "Count Draft Invoices", default=True,
        help="Include draft customer invoices not created from sales orders "
        "in the exposure.")
    credit_warning_threshold = fields.Float(
        "Near-Limit Threshold (%)", default=80.0,
        help="Customers above this share of their limit are flagged as near limit.")
    credit_allow_prepaid = fields.Boolean(
        "Allow Fully Prepaid Orders", default=True,
        help="An over-limit customer may still confirm an order that is fully paid.")
    credit_digest_enabled = fields.Boolean(
        "Daily Credit Digest",
        help="Email Credit Managers a daily list of customers over limit, on hold "
        "or with long-overdue invoices.")

    # --- Late-payment interest
    interest_policy_id = fields.Many2one(
        "account.interest.policy", string="Default Interest Policy",
        help="Applied to customers with no policy of their own or from their "
        "credit category. Leave empty to charge interest only where set explicitly.")
    interest_max_annual_rate = fields.Float(
        "Legal Maximum Annual Rate (%)",
        help="Policies above this annual-equivalent rate show a warning. "
        "0 means no maximum configured. Check the rules that apply to you.")

    # --- Payment-method surcharges
    surcharge_enabled = fields.Boolean("Payment-Method Surcharges")
    surcharge_max_percent = fields.Float(
        "Maximum Surcharge (%)", default=3.0,
        help="Rules cannot exceed this percentage. The 3% default reflects common "
        "card-network caps; check your card agreements and local law.")
    surcharge_refund_policy = fields.Selection(
        [("proportional", "Refund with the invoice"),
         ("keep", "Keep (not refunded)")],
        string="Surcharge on Refunds", default="proportional", required=True)
