from odoo import fields, models, tools
from odoo.tools import SQL

from ..models.sale_order import ORDER_PATHS, OUTCOMES


class SaleQuoteAnalysis(models.Model):
    """One row per quotation or order, for conversion metrics."""

    _name = "sale.quote.analysis"
    _description = "Quote Conversion Analysis"
    _auto = False
    _rec_name = "name"
    _order = "quote_date desc"

    order_id = fields.Many2one("sale.order", "Order", readonly=True)
    name = fields.Char("Reference", readonly=True)
    quote_date = fields.Datetime("Quotation Date", readonly=True)
    quote_sent_date = fields.Datetime("First Sent", readonly=True)
    date_confirmed = fields.Datetime("Confirmed On", readonly=True)
    lost_date = fields.Datetime("Lost On", readonly=True)
    user_id = fields.Many2one("res.users", "Salesperson", readonly=True)
    team_id = fields.Many2one("crm.team", "Sales Team", readonly=True)
    partner_id = fields.Many2one("res.partner", "Customer", readonly=True)
    commercial_partner_id = fields.Many2one("res.partner", "Customer Company", readonly=True)
    country_id = fields.Many2one("res.country", "Customer Country", readonly=True)
    company_id = fields.Many2one("res.company", readonly=True)
    currency_id = fields.Many2one("res.currency", readonly=True)
    state = fields.Selection([("draft", "Quotation"), ("sent", "Quotation Sent"), ("sale", "Sales Order"),
                              ("cancel", "Cancelled")], readonly=True)
    order_path = fields.Selection(ORDER_PATHS, "Order Path", readonly=True)
    quote_outcome = fields.Selection(OUTCOMES, "Outcome", readonly=True)
    lost_reason_id = fields.Many2one("sale.quote.lost.reason", "Lost Reason", readonly=True)
    was_sent = fields.Boolean("Sent to Customer", readonly=True)
    nbr = fields.Integer("# Quotations", readonly=True, aggregator="sum")
    amount = fields.Monetary("Amount", readonly=True, help="Untaxed, in company currency.")
    amount_won = fields.Monetary("Won Amount", readonly=True)
    amount_lost = fields.Monetary("Lost Amount", readonly=True)
    amount_open = fields.Monetary("Open Amount", readonly=True)
    win_rate = fields.Float("Win Rate (%)", readonly=True, aggregator="avg", digits=(16, 1),
                            help="Quotations the customer received: won ÷ (won + lost + expired). Open quotations, "
                            "quotations never sent and direct orders are not counted.")
    direct_share = fields.Float("Direct Orders (%)", readonly=True, aggregator="avg", digits=(16, 1),
                                help="Share of confirmed orders that were never quoted.")
    days_to_convert = fields.Float("Days to Convert", readonly=True, aggregator="avg", digits=(16, 1))
    quote_change_amount = fields.Monetary("Change Since Quote", readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        rate = SQL("CASE COALESCE(so.currency_rate, 0) WHEN 0 THEN 1.0 ELSE so.currency_rate END")
        self.env.cr.execute(SQL("""
            CREATE OR REPLACE VIEW %(table)s AS (
                SELECT
                    so.id AS id,
                    so.id AS order_id,
                    so.name AS name,
                    COALESCE(so.quote_date, so.create_date) AS quote_date,
                    so.quote_sent_date,
                    so.date_confirmed,
                    so.lost_date,
                    so.user_id,
                    so.team_id,
                    so.partner_id,
                    p.commercial_partner_id,
                    p.country_id,
                    so.company_id,
                    c.currency_id,
                    so.state,
                    so.order_path,
                    so.quote_outcome,
                    so.lost_reason_id,
                    (so.quote_sent_date IS NOT NULL OR so.quote_external IS TRUE) AS was_sent,
                    1 AS nbr,
                    so.amount_untaxed / %(rate)s AS amount,
                    CASE WHEN so.quote_outcome = 'won' THEN so.amount_untaxed / %(rate)s ELSE 0 END AS amount_won,
                    CASE WHEN so.quote_outcome IN ('lost', 'expired') THEN so.amount_untaxed / %(rate)s ELSE 0 END AS amount_lost,
                    CASE WHEN so.quote_outcome = 'open' THEN so.amount_untaxed / %(rate)s ELSE 0 END AS amount_open,
                    CASE WHEN so.quote_sent_date IS NULL AND so.quote_external IS NOT TRUE
                              AND COALESCE(so.order_path, '') != 'quoted' THEN NULL
                         WHEN so.quote_outcome = 'won' THEN 100.0
                         WHEN so.quote_outcome IN ('lost', 'expired') THEN 0.0 END AS win_rate,
                    CASE WHEN so.quote_outcome = 'won' AND so.order_path = 'direct' THEN 100.0
                         WHEN so.quote_outcome = 'won' THEN 0.0 END AS direct_share,
                    CASE WHEN so.order_path = 'quoted' THEN so.days_to_convert END AS days_to_convert,
                    so.quote_change_amount / %(rate)s AS quote_change_amount
                FROM sale_order so
                JOIN res_company c ON c.id = so.company_id
                LEFT JOIN res_partner p ON p.id = so.partner_id
                WHERE COALESCE(so.quote_outcome, 'open') != 'excluded'
            )
        """, table=SQL.identifier(self._table), rate=rate))

    def action_open_order(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "res_model": "sale.order", "view_mode": "form",
                "res_id": self.order_id.id}
