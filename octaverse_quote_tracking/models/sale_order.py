from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

ORDER_PATHS = [
    ("quoted", "Quoted"),
    ("direct", "Direct Order"),
    ("online", "Online Order"),
]
OUTCOMES = [
    ("open", "Open"),
    ("won", "Won"),
    ("lost", "Lost"),
    ("expired", "Expired"),
    ("excluded", "Excluded"),
]


class SaleOrder(models.Model):
    _inherit = "sale.order"

    quote_date = fields.Datetime("Quotation Date", copy=False, readonly=True, index=True,
                                 help="When the quotation was created.")
    quote_sent_date = fields.Datetime("First Sent", copy=False, readonly=True,
                                      help="When the quotation was first sent to the customer.")
    quote_send_count = fields.Integer("Times Sent", copy=False, readonly=True)
    quote_first_amount = fields.Monetary("Amount When First Sent", copy=False, readonly=True,
                                         currency_field="currency_id")
    quote_external = fields.Boolean(
        "Quoted Outside Odoo", copy=False, tracking=True,
        help="The customer received this quotation another way (phone, visit, their own portal). "
        "It counts as quoted rather than a direct order.")
    date_confirmed = fields.Datetime("Confirmed On", copy=False, readonly=True)
    order_path = fields.Selection(ORDER_PATHS, "Order Path", copy=False, readonly=True, index=True, tracking=True,
                                  help="Quoted: the customer had a quotation before ordering. Direct Order: confirmed "
                                  "without a quotation being sent. Online Order: placed by the customer online.")
    quote_outcome = fields.Selection(OUTCOMES, "Quote Outcome", copy=False, readonly=True, index=True, tracking=True,
                                     default="open")
    days_to_convert = fields.Float("Days to Convert", copy=False, readonly=True, aggregator="avg", digits=(16, 1),
                                   help="Days from the quotation being sent (or created, if quoted outside Odoo) "
                                   "to the order being confirmed.")
    quote_change_amount = fields.Monetary("Change Since Quote", copy=False, readonly=True, currency_field="currency_id",
                                          help="Confirmed untaxed amount minus the amount when first sent.")
    lost_reason_id = fields.Many2one("sale.quote.lost.reason", "Lost Reason", copy=False, readonly=True, tracking=True,
                                     index="btree_not_null")
    lost_note = fields.Text("Lost Details", copy=False, readonly=True)
    lost_date = fields.Datetime("Lost On", copy=False, readonly=True)
    quote_followup_date = fields.Datetime("Follow-up Scheduled", copy=False, readonly=True)
    quote_age_days = fields.Integer("Days Open", compute="_compute_quote_age_days")
    show_mark_lost = fields.Boolean(compute="_compute_show_mark_lost")
    quote_lost_reason_required = fields.Boolean(related="company_id.quote_lost_reason_required")

    @api.depends("quote_date", "quote_sent_date", "state")
    def _compute_quote_age_days(self):
        now = fields.Datetime.now()
        for order in self:
            start = order.quote_sent_date or order.quote_date
            order.quote_age_days = (now - start).days if start and order.state in ("draft", "sent") else 0

    @api.depends("state", "company_id.quote_lost_reason_required")
    def _compute_show_mark_lost(self):
        for order in self:
            order.show_mark_lost = order.state in ("draft", "sent")

    # ------------------------------------------------------------------ lifecycle hooks

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        for order in orders:
            order.with_context(tracking_disable=True).write({
                "quote_date": order.date_order or order.create_date or fields.Datetime.now(),
                "quote_outcome": "won" if order.state == "sale" else "open",
            })
        orders.filtered(lambda o: o.state == "sale")._quote_on_confirm()
        return orders

    def write(self, vals):
        newly_sent = self.env["sale.order"]
        if vals.get("state") == "sent":
            newly_sent = self.filtered(lambda o: o.state == "draft")
        res = super().write(vals)
        if newly_sent:
            newly_sent._quote_register_sent()
        return res

    def message_post(self, **kwargs):
        if self.env.context.get("mark_so_as_sent"):
            # sale moves drafts to 'sent' (counted in write); count re-sends of already-sent quotations here
            resent = self.filtered(lambda o: o.state == "sent")
            res = super().message_post(**kwargs)
            resent._quote_register_sent(count_send=True)
            return res
        return super().message_post(**kwargs)

    def _quote_register_sent(self, count_send=False):
        now = fields.Datetime.now()
        for order in self:
            vals = {}
            if not order.quote_sent_date:
                vals.update(quote_sent_date=now, quote_first_amount=order.amount_untaxed)
            if count_send or not order.quote_send_count:
                vals["quote_send_count"] = order.quote_send_count + 1
            if order.quote_outcome == "expired" and order.validity_date and order.validity_date >= fields.Date.today():
                vals["quote_outcome"] = "open"
            if vals:
                order.with_context(tracking_disable=True).write(vals)

    def action_confirm(self):
        res = super().action_confirm()
        self.filtered(lambda o: o.state == "sale")._quote_on_confirm()
        return res

    def _quote_path(self):
        self.ensure_one()
        if self.quote_sent_date or self.quote_external or self.signed_on:
            return "quoted"
        if "website_id" in self._fields and self.website_id:
            return "online"
        if self.env.user._is_public() or self.env.user.share:
            return "online"
        return "direct"

    def _quote_on_confirm(self):
        for order in self:
            confirmed = order.date_order or fields.Datetime.now()
            path = order._quote_path()
            start = order.quote_sent_date or order.quote_date
            vals = {
                "date_confirmed": confirmed,
                "order_path": path,
                "quote_outcome": "won",
                "days_to_convert": max((confirmed - start).total_seconds() / 86400.0, 0.0) if start and path == "quoted" else 0.0,
                "quote_change_amount": order.amount_untaxed - order.quote_first_amount if order.quote_sent_date else 0.0,
                "lost_reason_id": False, "lost_note": False, "lost_date": False,
            }
            order.with_context(tracking_disable=True).write(vals)
            if path == "quoted":
                order.activity_ids.filtered(
                    lambda a: a.activity_type_id == self.env.ref("mail.mail_activity_data_todo")
                    and a.summary == _("Follow up on quotation")).action_feedback(feedback=_("Quotation confirmed."))

    def _action_cancel(self):
        quotes = self.filtered(lambda o: o.state in ("draft", "sent"))
        res = super()._action_cancel()
        reason = self.env["sale.quote.lost.reason"].browse(self.env.context.get("quote_lost_reason_id"))
        note = self.env.context.get("quote_lost_note")
        now = fields.Datetime.now()
        for order in quotes:
            order.with_context(tracking_disable=True).write({
                "quote_outcome": "excluded" if reason.exclude_from_metrics else "lost",
                "lost_reason_id": reason.id or False,
                "lost_note": note or False,
                "lost_date": now,
            })
        return res

    def action_draft(self):
        reopened = self.filtered(lambda o: o.state == "cancel")
        res = super().action_draft()
        reopened.with_context(tracking_disable=True).write({
            "quote_outcome": "open", "lost_reason_id": False, "lost_note": False, "lost_date": False,
            "order_path": False, "date_confirmed": False, "days_to_convert": 0.0,
        })
        return res

    def action_mark_lost(self):
        quotes = self.filtered(lambda o: o.state in ("draft", "sent"))
        if not quotes:
            raise UserError(_("Only quotations can be marked as lost."))
        return {
            "name": _("Why was this quotation lost?") if len(quotes) == 1 else _("Why were these quotations lost?"),
            "type": "ir.actions.act_window",
            "res_model": "sale.quote.lost",
            "view_mode": "form",
            "target": "new",
            "context": {"default_order_ids": quotes.ids},
        }

    # ------------------------------------------------------------------ scheduled jobs

    @api.model
    def _cron_quote_lifecycle(self):
        today = fields.Date.context_today(self)
        now = fields.Datetime.now()
        # 1. expired
        expired = self.search([("state", "in", ("draft", "sent")), ("quote_outcome", "=", "open"),
                               ("validity_date", "<", today)])
        expired.with_context(tracking_disable=True).write({"quote_outcome": "expired"})
        # 2. auto-cancel long-expired quotations
        reason = self.env.ref("octaverse_quote_tracking.lost_reason_expired", raise_if_not_found=False)
        for company in self.env["res.company"].search([("quote_expire_cancel_days", ">", 0)]):
            limit = today - timedelta(days=company.quote_expire_cancel_days)
            stale = self.search([("company_id", "=", company.id), ("state", "in", ("draft", "sent")),
                                 ("validity_date", "<", limit)])
            if stale:
                stale.with_context(quote_lost_reason_id=reason.id if reason else False,
                                   quote_lost_note=_("Cancelled automatically %s days after expiry.",
                                                     company.quote_expire_cancel_days))._action_cancel()
                stale.write({"quote_outcome": "expired"})
        # 3. follow-ups
        todo = self.env.ref("mail.mail_activity_data_todo")
        for company in self.env["res.company"].search([("quote_followup_days", ">", 0)]):
            limit = now - timedelta(days=company.quote_followup_days)
            quotes = self.search([("company_id", "=", company.id), ("state", "=", "sent"),
                                  ("quote_outcome", "=", "open"), ("quote_followup_date", "=", False),
                                  ("quote_sent_date", "<=", limit)])
            for order in quotes:
                if order.activity_ids:
                    continue
                order.activity_schedule(
                    activity_type_id=todo.id,
                    summary=_("Follow up on quotation"),
                    note=_("Sent %(days)s days ago (%(amount)s) with no answer yet.",
                           days=round((now - order.quote_sent_date).total_seconds() / 86400),
                           amount=order.currency_id.format(order.amount_untaxed)),
                    user_id=order.user_id.id or self.env.uid,
                )
                order.with_context(tracking_disable=True).quote_followup_date = now
        return True
