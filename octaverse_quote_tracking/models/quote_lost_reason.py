from odoo import fields, models


class SaleQuoteLostReason(models.Model):
    _name = "sale.quote.lost.reason"
    _description = "Quotation Lost Reason"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    exclude_from_metrics = fields.Boolean(
        "Exclude from Metrics",
        help="Quotations lost for this reason (duplicates, mistakes, tests) are left out of win rates.")
    note_required = fields.Boolean("Note Required", help="Ask the salesperson for details, e.g. which competitor.")
    company_id = fields.Many2one("res.company", help="Leave empty to use in every company.")
