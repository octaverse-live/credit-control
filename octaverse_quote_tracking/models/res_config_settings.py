from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    quote_lost_reason_required = fields.Boolean(related="company_id.quote_lost_reason_required", readonly=False)
    quote_followup_days = fields.Integer(related="company_id.quote_followup_days", readonly=False)
    quote_expire_cancel_days = fields.Integer(related="company_id.quote_expire_cancel_days", readonly=False)
