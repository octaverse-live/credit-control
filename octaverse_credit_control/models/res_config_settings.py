from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    credit_block_sale = fields.Boolean(related="company_id.credit_block_sale", readonly=False)
    credit_block_delivery = fields.Boolean(related="company_id.credit_block_delivery", readonly=False)
    credit_block_invoice = fields.Boolean(related="company_id.credit_block_invoice", readonly=False)
    credit_overdue_hold_days = fields.Integer(related="company_id.credit_overdue_hold_days", readonly=False)
    credit_include_draft_invoices = fields.Boolean(
        related="company_id.credit_include_draft_invoices", readonly=False)
    credit_warning_threshold = fields.Float(related="company_id.credit_warning_threshold", readonly=False)
    credit_allow_prepaid = fields.Boolean(related="company_id.credit_allow_prepaid", readonly=False)
    credit_digest_enabled = fields.Boolean(related="company_id.credit_digest_enabled", readonly=False)
    interest_policy_id = fields.Many2one(related="company_id.interest_policy_id", readonly=False)
    interest_max_annual_rate = fields.Float(related="company_id.interest_max_annual_rate", readonly=False)
    surcharge_enabled = fields.Boolean(related="company_id.surcharge_enabled", readonly=False)
    surcharge_max_percent = fields.Float(related="company_id.surcharge_max_percent", readonly=False)
    surcharge_refund_policy = fields.Selection(related="company_id.surcharge_refund_policy", readonly=False)
