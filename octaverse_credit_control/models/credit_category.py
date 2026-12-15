from odoo import fields, models


class AccountCreditCategory(models.Model):
    _name = "account.credit.category"
    _description = "Customer Credit Category"
    _order = "sequence, name"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", help="Leave empty to share across companies.")
    currency_id = fields.Many2one(
        "res.currency", compute="_compute_currency_id",
        help="Limits are expressed in the company currency.")
    credit_limit = fields.Monetary(
        "Default Credit Limit",
        help="Used for customers in this category that have no limit of their own. "
        "0 means the company default applies.")
    override_policy = fields.Boolean(
        "Own Blocking Policy",
        help="Use the blocking options below instead of the company settings.")
    credit_block_sale = fields.Boolean("Block Sales Order Confirmation", default=True)
    credit_block_delivery = fields.Boolean("Block Delivery Validation")
    credit_block_invoice = fields.Boolean("Block Invoice Posting")
    credit_overdue_hold_days = fields.Integer("Overdue Hold (days)")
    interest_policy_id = fields.Many2one("account.interest.policy", string="Interest Policy")
    partner_count = fields.Integer(compute="_compute_partner_count")

    def _compute_currency_id(self):
        for category in self:
            category.currency_id = (category.company_id or self.env.company).currency_id

    def _compute_partner_count(self):
        Partner = self.env["res.partner"]
        for category in self:
            category.partner_count = Partner.search_count([("credit_category_id", "=", category.id)])
