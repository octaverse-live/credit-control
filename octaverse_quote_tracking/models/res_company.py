from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    quote_lost_reason_required = fields.Boolean(
        "Lost Reason Required", default=True,
        help="Cancelling a quotation asks why it was lost.")
    quote_followup_days = fields.Integer(
        "Follow Up After (days)", default=3,
        help="Schedule a follow-up activity for the salesperson when a sent quotation has had no answer "
        "for this many days. 0 = never.")
    quote_expire_cancel_days = fields.Integer(
        "Cancel Expired After (days)", default=0,
        help="Cancel quotations this many days after their expiration date, as lost with reason Expired. "
        "0 = never cancel automatically.")
