from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleQuoteLost(models.TransientModel):
    _name = "sale.quote.lost"
    _description = "Mark Quotation as Lost"

    order_ids = fields.Many2many("sale.order", string="Quotations", required=True)
    lost_reason_id = fields.Many2one(
        "sale.quote.lost.reason", "Reason",
        domain="['|', ('company_id', '=', False), ('company_id', 'in', allowed_company_ids)]")
    reason_required = fields.Boolean(compute="_compute_reason_required")
    note_required = fields.Boolean(related="lost_reason_id.note_required")
    lost_note = fields.Text("Details", help="e.g. which competitor won, the price they offered, when to try again.")
    amount_total = fields.Monetary("Amount", compute="_compute_amount", currency_field="currency_id")
    currency_id = fields.Many2one("res.currency", compute="_compute_amount")

    @api.depends("order_ids")
    def _compute_reason_required(self):
        for wiz in self:
            wiz.reason_required = any(wiz.order_ids.company_id.mapped("quote_lost_reason_required"))

    @api.depends("order_ids")
    def _compute_amount(self):
        for wiz in self:
            wiz.currency_id = wiz.order_ids[:1].currency_id or self.env.company.currency_id
            wiz.amount_total = sum(wiz.order_ids.mapped("amount_untaxed"))

    def action_mark_lost(self):
        self.ensure_one()
        if self.reason_required and not self.lost_reason_id:
            raise UserError(_("Choose why the quotation was lost."))
        if self.note_required and not (self.lost_note or "").strip():
            raise UserError(_("Add details for the reason %s.", self.lost_reason_id.name))
        quotes = self.order_ids.filtered(lambda o: o.state in ("draft", "sent"))
        if not quotes:
            raise UserError(_("These quotations are no longer open."))
        quotes.with_context(quote_lost_reason_id=self.lost_reason_id.id,
                            quote_lost_note=self.lost_note)._action_cancel()
        body = _("Quotation lost: %s", self.lost_reason_id.name or _("no reason given"))
        if self.lost_note:
            body += " (%s)" % self.lost_note
        for order in quotes:
            order.message_post(body=body)
        return {"type": "ir.actions.act_window_close"}
