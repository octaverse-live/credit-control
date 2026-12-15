from odoo import fields, models

from ..models.sale_order import ORDER_PATHS, OUTCOMES


class SaleReport(models.Model):
    _inherit = "sale.report"

    order_path = fields.Selection(ORDER_PATHS, "Order Path", readonly=True)
    quote_outcome = fields.Selection(OUTCOMES, "Quote Outcome", readonly=True)

    def _select_dict(self, table):
        res = super()._select_dict(table)
        res["order_path"] = table.order_id.order_path
        res["quote_outcome"] = table.order_id.quote_outcome
        return res
