from datetime import timedelta

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import formatLang

ACTIONS = ("sale", "delivery", "invoice")
MANAGED_FIELDS = {"credit_category_id", "credit_hold", "credit_hold_reason",
                  "interest_policy_id", "surcharge_exempt"}
ACTION_LABELS = {
    "sale": "confirm this sales order",
    "delivery": "validate this delivery",
    "invoice": "post this invoice",
}


class ResPartner(models.Model):
    _inherit = "res.partner"

    credit_category_id = fields.Many2one(
        "account.credit.category", string="Credit Category", company_dependent=True,
        domain="['|', ('company_id', '=', False), ('company_id', '=', current_company_id)]")
    credit_hold = fields.Boolean(
        "Credit Hold", company_dependent=True,
        help="Manual hold: blocks sales order confirmation and deliveries "
        "whatever the balance.")
    credit_hold_reason = fields.Char("Hold Reason", company_dependent=True)
    credit_hold_date = fields.Date("Hold Since", company_dependent=True)
    credit_hold_user_id = fields.Many2one("res.users", string="Hold Set By", company_dependent=True)
    interest_policy_id = fields.Many2one(
        "account.interest.policy", string="Interest Policy", company_dependent=True,
        help="Late-payment interest policy for this customer. Falls back to the "
        "credit category, then the company default.")
    surcharge_exempt = fields.Boolean(
        "Exempt from Surcharges", company_dependent=True)

    credit_exposure = fields.Monetary(
        "Credit Exposure", compute="_compute_credit_control_amounts",
        currency_field="credit_company_currency_id",
        help="Open receivables + confirmed orders not yet invoiced + draft invoices.")
    credit_effective_limit = fields.Monetary(
        "Effective Credit Limit", compute="_compute_credit_control_amounts",
        currency_field="credit_company_currency_id")
    credit_available = fields.Monetary(
        "Available Credit", compute="_compute_credit_control_amounts",
        currency_field="credit_company_currency_id")
    credit_overdue_amount = fields.Monetary(
        "Overdue Amount", compute="_compute_credit_control_amounts",
        currency_field="credit_company_currency_id")
    credit_company_currency_id = fields.Many2one(
        "res.currency", compute="_compute_credit_control_amounts")

    @api.depends_context("company")
    def _compute_credit_control_amounts(self):
        company = self.env.company
        for partner in self:
            commercial = partner.commercial_partner_id
            partner.credit_company_currency_id = company.currency_id
            if not commercial.id:
                partner.credit_exposure = partner.credit_effective_limit = 0.0
                partner.credit_available = partner.credit_overdue_amount = 0.0
                continue
            exposure = commercial._credit_get_exposure(company)
            limit = commercial._credit_get_limit(company)
            partner.credit_exposure = exposure
            partner.credit_effective_limit = limit
            partner.credit_available = (limit - exposure) if limit else 0.0
            partner.credit_overdue_amount = commercial._credit_get_overdue(company)["amount"]

    def write(self, vals):
        if (MANAGED_FIELDS & set(vals) and not self.env.su
                and not self.env.user.has_group("octaverse_credit_control.group_credit_manager")):
            raise AccessError(_("Only Credit Managers can change credit categories, holds, "
                                "interest policies or surcharge exemptions."))
        if vals.get("credit_hold") and "credit_hold_date" not in vals:
            vals = dict(vals, credit_hold_date=fields.Date.context_today(self),
                        credit_hold_user_id=self.env.uid)
        if "credit_hold" in vals and not vals["credit_hold"]:
            vals = dict(vals, credit_hold_date=False, credit_hold_user_id=False)
        res = super().write(vals)
        if "credit_hold" in vals:
            for partner in self:
                if vals["credit_hold"]:
                    body = _("Credit hold set: %s", vals.get("credit_hold_reason") or partner.credit_hold_reason or "-")
                else:
                    body = _("Credit hold released.")
                partner.message_post(body=body)
        return res

    # ------------------------------------------------------------------
    # Policy resolution
    # ------------------------------------------------------------------
    def _credit_get_policy(self, company):
        """Effective blocking policy: credit category (if it overrides) else company."""
        self.ensure_one()
        category = self.with_company(company).credit_category_id
        source = category if category and category.override_policy else company
        return {
            "sale": source.credit_block_sale,
            "delivery": source.credit_block_delivery,
            "invoice": source.credit_block_invoice,
            "overdue_hold_days": source.credit_overdue_hold_days,
        }

    def _credit_get_limit(self, company):
        """Partner's own limit, else category default, else company default. 0 = none."""
        self.ensure_one()
        partner = self.with_company(company).sudo()
        if partner.use_partner_credit_limit:
            return partner.credit_limit
        category = partner.credit_category_id
        if category and category.credit_limit:
            return category.credit_limit
        return partner.credit_limit

    def _credit_get_interest_policy(self, company):
        self.ensure_one()
        partner = self.with_company(company).sudo()
        return (partner.interest_policy_id
                or partner.credit_category_id.interest_policy_id
                or company.interest_policy_id)

    # ------------------------------------------------------------------
    # Exposure
    # ------------------------------------------------------------------
    def _credit_get_draft_invoice_amount(self, company, exclude_moves=None):
        """Draft customer invoices/refunds not stemming from sales orders, in
        company currency. Lines coming from sales orders are already counted in
        the orders' amount to invoice."""
        self.ensure_one()
        domain = [
            ("company_id", "=", company.id),
            ("state", "=", "draft"),
            ("move_type", "in", ("out_invoice", "out_refund")),
            ("commercial_partner_id", "=", self.id),
            ("is_interest_invoice", "=", False),
        ]
        if exclude_moves:
            domain.append(("id", "not in", exclude_moves.ids))
        total = 0.0
        for move in self.env["account.move"].sudo().search(domain):
            lines = move.invoice_line_ids.filtered(
                lambda line: line.display_type == "product" and not line.sale_line_ids)
            amount = sum(lines.mapped("price_total"))
            rate = move.invoice_currency_rate or 1.0
            sign = -1 if move.move_type == "out_refund" else 1
            total += sign * amount / rate
        return total

    def _credit_get_exposure(self, company, exclude_moves=None):
        """Receivable balance + confirmed SO not yet invoiced + draft invoices,
        in company currency."""
        self.ensure_one()
        partner = self.commercial_partner_id.sudo().with_company(company)
        # native `credit` / `credit_to_invoice` are non-stored and may be cached stale
        # within a transaction (e.g. two orders confirmed in a row)
        self.env.flush_all()
        partner.invalidate_recordset(["credit", "debit", "credit_to_invoice"])
        exposure = partner.credit
        # credit_to_invoice is only computed by `sale` when the native switch is on
        if company.account_use_credit_limit:
            exposure += partner.credit_to_invoice
        # don't leave values in cache that the action being checked will make stale
        partner.invalidate_recordset(["credit", "debit", "credit_to_invoice"])
        if company.credit_include_draft_invoices:
            exposure += partner._credit_get_draft_invoice_amount(company, exclude_moves)
        return exposure

    def _credit_get_overdue(self, company, days=0):
        """Open receivables overdue by more than `days` days."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        lines = self.env["account.move.line"].sudo().search([
            ("company_id", "=", company.id),
            ("partner_id.commercial_partner_id", "=", self.commercial_partner_id.id),
            ("account_type", "=", "asset_receivable"),
            ("parent_state", "=", "posted"),
            ("reconciled", "=", False),
            ("amount_residual", ">", 0),
            ("date_maturity", "<", today - timedelta(days=days)),
        ], order="date_maturity asc")
        return {
            "amount": sum(lines.mapped("amount_residual")),
            "oldest_date": lines[:1].date_maturity,
            "oldest_move": lines[:1].move_id,
        }

    # ------------------------------------------------------------------
    # The check
    # ------------------------------------------------------------------
    def _credit_check(self, company, action, amount=0.0, record=None, exclude_moves=None):
        """Return None when `action` is allowed, else a dict describing the block.

        :param company: company the document belongs to
        :param action: 'sale', 'delivery' or 'invoice'
        :param amount: extra exposure the document adds, in company currency
        :param record: the document (used to find an approved override)
        """
        assert action in ACTIONS
        if not self:
            return None
        self.ensure_one()
        partner = self.commercial_partner_id
        if not company.account_use_credit_limit or self.env.context.get("credit_control_skip"):
            return None
        policy = partner._credit_get_policy(company)
        on_hold = partner.with_company(company).sudo().credit_hold
        if not policy[action] and not (on_hold and action in ("sale", "delivery")):
            return None

        currency = company.currency_id
        reasons = []
        limit = partner._credit_get_limit(company)
        exposure = partner._credit_get_exposure(company, exclude_moves=exclude_moves)
        total = exposure + amount
        overdue = {"amount": 0.0, "oldest_date": False, "oldest_move": self.env["account.move"]}
        if on_hold and action in ("sale", "delivery"):
            reasons.append("hold")
        if policy[action]:
            if limit and currency.compare_amounts(total, limit) > 0:
                reasons.append("limit")
            if policy["overdue_hold_days"] > 0:
                overdue = partner._credit_get_overdue(company, policy["overdue_hold_days"])
                if currency.compare_amounts(overdue["amount"], 0.0) > 0:
                    reasons.append("overdue")
        if not reasons:
            return None

        Override = self.env["account.credit.override"].sudo()
        override = Override._find_valid(partner, company, record)
        if override:
            override._consume(record)
            return None

        info = {
            "partner": partner,
            "company": company,
            "action": action,
            "record": record,
            "reasons": reasons,
            "limit": limit,
            "exposure": exposure,
            "amount": amount,
            "total": total,
            "overdue_amount": overdue["amount"],
            "oldest_overdue_date": overdue["oldest_date"],
            "oldest_overdue_move": overdue["oldest_move"],
            "hold_reason": partner.with_company(company).sudo().credit_hold_reason,
        }
        info["message"] = partner._credit_block_message(info)
        return info

    def _credit_block_message(self, info):
        fmt = lambda value: formatLang(self.env, value, currency_obj=info["company"].currency_id)  # noqa: E731
        if not self.env.user._is_internal():
            return _("This order needs a credit review before it can be confirmed. "
                     "Our team will contact you shortly.")
        lines = [_("You cannot %(action)s: %(partner)s is blocked by credit control.",
                   action=_(ACTION_LABELS[info["action"]]), partner=info["partner"].display_name)]
        if "hold" in info["reasons"]:
            lines.append(_("- Manual credit hold: %s", info["hold_reason"] or _("no reason given")))
        if "limit" in info["reasons"]:
            lines.append(_("- Credit limit %(limit)s exceeded: exposure %(exposure)s + this document "
                           "%(amount)s = %(total)s.", limit=fmt(info["limit"]), exposure=fmt(info["exposure"]),
                           amount=fmt(info["amount"]), total=fmt(info["total"])))
        if "overdue" in info["reasons"]:
            lines.append(_("- Overdue invoices: %(amount)s, oldest due %(date)s (%(move)s).",
                           amount=fmt(info["overdue_amount"]), date=info["oldest_overdue_date"],
                           move=info["oldest_overdue_move"].name))
        lines.append(_("Ask a Credit Manager to approve an override."))
        return "\n".join(lines)

    def _credit_block_message_html(self, info):
        return Markup("<br/>").join(info["message"].split("\n"))

    def action_open_credit_overrides(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "octaverse_credit_control.action_credit_override")
        action["domain"] = [("partner_id", "=", self.commercial_partner_id.id)]
        action["context"] = {"default_partner_id": self.commercial_partner_id.id}
        return action
