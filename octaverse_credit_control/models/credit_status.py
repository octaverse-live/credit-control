from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.tools.misc import formatLang

STATUS = [
    ("ok", "Within Limit"),
    ("near", "Near Limit"),
    ("over", "Over Limit"),
    ("overdue", "Overdue Hold"),
    ("hold", "Manual Hold"),
]


class AccountCreditStatus(models.Model):
    """Daily snapshot per customer and company, for the credit dashboard and digest.
    Real-time blocking never reads this table: it recomputes exposure live."""

    _name = "account.credit.status"
    _description = "Customer Credit Status"
    _order = "status_rank desc, utilization desc"
    _rec_name = "partner_id"

    partner_id = fields.Many2one("res.partner", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one("res.company", required=True, index=True, ondelete="cascade")
    currency_id = fields.Many2one(related="company_id.currency_id")
    salesperson_id = fields.Many2one(related="partner_id.user_id", string="Salesperson")
    credit_category_id = fields.Many2one("account.credit.category", string="Category")
    credit_limit = fields.Monetary()
    exposure = fields.Monetary()
    available = fields.Monetary()
    utilization = fields.Float("Utilization (%)", aggregator="avg")
    overdue_amount = fields.Monetary()
    oldest_overdue_date = fields.Date()
    on_hold = fields.Boolean()
    status = fields.Selection(STATUS, required=True, default="ok")
    status_rank = fields.Integer()
    last_update = fields.Datetime()

    _partner_company_uniq = models.Constraint(
        "UNIQUE(partner_id, company_id)", "One status line per customer and company.")

    @api.model
    def _candidate_partners(self, company):
        Partner = self.env["res.partner"].sudo()
        lines = self.env["account.move.line"].sudo()._read_group(
            [("company_id", "=", company.id), ("account_type", "=", "asset_receivable"),
             ("parent_state", "=", "posted"), ("reconciled", "=", False)],
            groupby=["partner_id"])
        partners = Partner.browse([p.id for (p,) in lines if p]).commercial_partner_id
        orders = self.env["sale.order"].sudo()._read_group(
            [("company_id", "=", company.id), ("state", "=", "sale"),
             ("invoice_status", "in", ("to invoice", "no"))], groupby=["partner_invoice_id"])
        partners |= Partner.browse([p.id for (p,) in orders if p]).commercial_partner_id
        held = Partner.with_company(company).search([("credit_hold", "=", True)])
        return partners | held.commercial_partner_id

    @api.model
    def _refresh_company(self, company):
        now = fields.Datetime.now()
        threshold = company.credit_warning_threshold or 0.0
        currency = company.currency_id
        existing = {s.partner_id.id: s for s in self.sudo().search([("company_id", "=", company.id)])}
        seen = set()
        for partner in self._candidate_partners(company):
            limit = partner._credit_get_limit(company)
            exposure = partner._credit_get_exposure(company)
            policy = partner._credit_get_policy(company)
            hold_days = policy["overdue_hold_days"]
            overdue = partner._credit_get_overdue(company, hold_days if hold_days > 0 else 0)
            on_hold = partner.with_company(company).sudo().credit_hold
            utilization = (exposure / limit * 100.0) if limit else 0.0
            if on_hold:
                status, rank = "hold", 4
            elif hold_days > 0 and currency.compare_amounts(overdue["amount"], 0) > 0:
                status, rank = "overdue", 3
            elif limit and currency.compare_amounts(exposure, limit) > 0:
                status, rank = "over", 2
            elif limit and threshold and utilization >= threshold:
                status, rank = "near", 1
            else:
                status, rank = "ok", 0
            vals = {
                "partner_id": partner.id, "company_id": company.id,
                "credit_category_id": partner.with_company(company).credit_category_id.id,
                "credit_limit": limit, "exposure": exposure,
                "available": (limit - exposure) if limit else 0.0,
                "utilization": utilization, "overdue_amount": overdue["amount"],
                "oldest_overdue_date": overdue["oldest_date"], "on_hold": on_hold,
                "status": status, "status_rank": rank, "last_update": now,
            }
            if partner.id in existing:
                existing[partner.id].sudo().write(vals)
            else:
                self.sudo().create(vals)
            seen.add(partner.id)
        stale = [s.id for pid, s in existing.items() if pid not in seen]
        self.sudo().browse(stale).unlink()

    def action_refresh(self):
        """Header button of the Credit Review list (called with the selected ids, if any)."""
        for company in self.env.companies:
            if company.account_use_credit_limit:
                self._refresh_company(company)
        return {"type": "ir.actions.client", "tag": "reload"}

    @api.model
    def _cron_refresh(self):
        for company in self.env["res.company"].sudo().search([("account_use_credit_limit", "=", True)]):
            self.with_company(company)._refresh_company(company)
            if company.credit_digest_enabled:
                self._send_digest(company)

    @api.model
    def _send_digest(self, company):
        lines = self.sudo().search([("company_id", "=", company.id),
                                    ("status", "in", ("near", "over", "overdue", "hold"))])
        group = self.env.ref("octaverse_credit_control.group_credit_manager", raise_if_not_found=False)
        recipients = group.sudo().user_ids.filtered(
            lambda u: u.active and u.email and company in u.company_ids) if group else []
        if not lines or not recipients:
            return False
        labels = dict(STATUS)
        fmt = lambda v: formatLang(self.env, v, currency_obj=company.currency_id)  # noqa: E731
        rows = Markup("").join(
            Markup("<tr><td>%s</td><td>%s</td><td style='text-align:right'>%s</td>"
                   "<td style='text-align:right'>%s</td><td style='text-align:right'>%s</td></tr>") % (
                escape(line.partner_id.display_name), labels[line.status],
                fmt(line.exposure), fmt(line.credit_limit), fmt(line.overdue_amount))
            for line in lines)
        body = Markup(
            "<p>%s</p><table border='1' cellpadding='4' style='border-collapse:collapse'>"
            "<tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr>%s</table>") % (
            _("Credit review for %s:", company.name), _("Customer"), _("Status"),
            _("Exposure"), _("Limit"), _("Overdue"), rows)
        self.env["mail.mail"].sudo().create({
            "subject": _("Credit digest: %(count)s customers need attention (%(company)s)",
                         count=len(lines), company=company.name),
            "body_html": body,
            "email_to": ",".join(recipients.mapped("email_formatted")),
            "auto_delete": True,
        })
        return True
