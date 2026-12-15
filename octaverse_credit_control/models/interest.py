from collections import defaultdict
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class AccountInterestPolicy(models.Model):
    _name = "account.interest.policy"
    _description = "Late-Payment Interest Policy"
    _order = "company_id, name"

    name = fields.Char(required=True, translate=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    rate_type = fields.Selection(
        [("annual", "Annual %"), ("monthly", "Monthly %")], default="annual", required=True)
    rate = fields.Float("Rate (%)", digits=(16, 4), required=True)
    annual_rate = fields.Float(
        "Annual Equivalent (%)", compute="_compute_annual_rate", digits=(16, 4),
        help="Simple-interest annual equivalent, used for the legal-maximum check.")
    exceeds_legal_max = fields.Boolean(compute="_compute_annual_rate")
    grace_days = fields.Integer(
        "Grace Days", help="No interest accrues until this many days after the due date.")
    fixed_fee = fields.Monetary(
        "Fixed Fee per Invoice", help="Charged once per overdue invoice, with its first interest charge.")
    min_amount = fields.Monetary(
        "Minimum Charge",
        help="Charges below this amount are not invoiced yet; they keep accruing until a later run.")
    cap_type = fields.Selection(
        [("none", "No Cap"), ("percent", "% of Invoice"), ("amount", "Fixed Amount")],
        default="none", required=True, string="Cap")
    cap_value = fields.Float("Cap Value")
    skip_individuals = fields.Boolean(
        "Skip Individuals (B2C)",
        help="Do not charge customers that Odoo does not treat as companies. Since Odoo 20 "
        "a contact counts as a company only when it has a tax ID, so many US business "
        "customers would be skipped too: enable with care.")
    charge_paid_late = fields.Boolean(
        "Charge Invoices Paid Late", default=True,
        help="Also charge interest for the overdue period of invoices already paid, "
        "if that period was not charged before.")
    scheduled = fields.Boolean(
        "Charge Every Month",
        help="Include this policy in the monthly scheduled run. Otherwise interest is only "
        "charged when someone runs Charge Late Interest.")
    auto_post = fields.Boolean(
        "Post Automatically",
        help="The scheduled run posts interest invoices. Otherwise they stay draft for review.")
    product_id = fields.Many2one(
        "product.product", required=True, string="Interest Product",
        default=lambda self: self.env.ref("octaverse_credit_control.product_late_interest", raise_if_not_found=False))
    fee_product_id = fields.Many2one(
        "product.product", string="Fee Product",
        default=lambda self: self.env.ref("octaverse_credit_control.product_late_fee", raise_if_not_found=False))
    journal_id = fields.Many2one(
        "account.journal", required=True, domain="[('type', '=', 'sale'), ('company_id', '=', company_id)]",
        default=lambda self: self.env["account.journal"].search(
            [("type", "=", "sale"), ("company_id", "=", self.env.company.id)], limit=1))
    invoice_note = fields.Text(
        "Note on Interest Invoice", translate=True,
        default=lambda self: _("Interest charged on overdue invoices under our payment terms."))

    @api.depends("rate", "rate_type", "company_id.interest_max_annual_rate")
    def _compute_annual_rate(self):
        for policy in self:
            policy.annual_rate = policy.rate * (12.0 if policy.rate_type == "monthly" else 1.0)
            legal_max = policy.company_id.interest_max_annual_rate
            policy.exceeds_legal_max = bool(legal_max) and policy.annual_rate > legal_max

    @api.constrains("rate", "grace_days", "cap_value", "fixed_fee", "min_amount")
    def _check_values(self):
        for policy in self:
            if policy.rate < 0 or policy.grace_days < 0 or policy.cap_value < 0 \
                    or policy.fixed_fee < 0 or policy.min_amount < 0:
                raise ValidationError(_("Interest policy values cannot be negative."))

    # ------------------------------------------------------------------
    # Engine
    # ------------------------------------------------------------------
    def _daily_rate(self):
        self.ensure_one()
        return self.annual_rate / 100.0 / 365.0

    @api.model
    def _get_charged_lines(self, move):
        return self.env["account.interest.line"].sudo().search([
            ("source_move_id", "=", move.id),
            "|", ("interest_move_state", "!=", "cancel"), ("waived", "=", True)])

    def _compute_for_move(self, move, as_of):
        """Interest due on `move` for the not-yet-charged period up to `as_of`.

        Interest accrues daily on the outstanding balance once the grace period
        has passed. Payments reduce the balance from their reconciliation date.
        Returns None when nothing should be charged now."""
        self.ensure_one()
        currency = move.currency_id
        if not move.invoice_date_due:
            return None
        accrual_start = move.invoice_date_due + timedelta(days=self.grace_days)
        charged = self._get_charged_lines(move)
        last_charged = max(charged.mapped("date_to")) if charged else None
        period_start = max(accrual_start, last_charged) if last_charged else accrual_start
        if as_of <= period_start:
            return None
        receivable = move.line_ids.filtered(lambda line: line.account_type == "asset_receivable")
        original = sum(receivable.mapped("amount_currency"))
        if currency.compare_amounts(original, 0.0) <= 0:
            return None
        if not self.charge_paid_late and currency.is_zero(move.amount_residual):
            return None
        events = [(partial.max_date, partial.debit_amount_currency)
                  for partial in receivable.matched_credit_ids]
        # payments registered without a journal entry (no outstanding account) are
        # matched to the invoice but not reconciled: count them from their date
        for payment in move.matched_payment_ids.filtered(
                lambda p: not p.move_id and p.state not in ("draft", "canceled", "rejected")):
            amount = payment.currency_id._convert(payment.amount, currency, move.company_id, payment.date)
            events.append((payment.date, min(amount, original)))
        events.sort()
        # nothing is due if the invoice was settled before the grace period ended
        unpaid_at_start = original - sum(amount for date, amount in events if date <= accrual_start)
        if currency.compare_amounts(unpaid_at_start, 0.0) <= 0:
            return None
        balance = original - sum(amount for date, amount in events if date <= period_start)
        balance_days = 0.0
        cursor = period_start
        for date, amount in events:
            if date <= period_start or date > as_of:
                continue
            balance_days += max(balance, 0.0) * (date - cursor).days
            balance -= amount
            cursor = date
        balance_days += max(balance, 0.0) * (as_of - cursor).days
        days = (as_of - period_start).days
        interest = currency.round(balance_days * self._daily_rate())

        company_currency = move.company_id.currency_id
        to_move_currency = lambda value: company_currency._convert(  # noqa: E731
            value, currency, move.company_id, as_of)
        if self.cap_type != "none":
            cap = (original * self.cap_value / 100.0 if self.cap_type == "percent"
                   else to_move_currency(self.cap_value))
            already = sum(charged.mapped("interest_amount"))
            interest = min(interest, max(currency.round(cap - already), 0.0))
        fee = currency.round(to_move_currency(self.fixed_fee)) if (self.fixed_fee and not charged) else 0.0
        total = interest + fee
        if currency.compare_amounts(total, 0.0) <= 0:
            return None
        if self.min_amount and currency.compare_amounts(total, to_move_currency(self.min_amount)) < 0:
            return None
        return {
            "policy_id": self.id,
            "company_id": move.company_id.id,
            "partner_id": move.commercial_partner_id.id,
            "source_move_id": move.id,
            "currency_id": currency.id,
            "date_from": period_start,
            "date_to": as_of,
            "days": days,
            "base_amount": currency.round(balance_days / days) if days else 0.0,
            "rate": self.annual_rate,
            "interest_amount": interest,
            "fee_amount": fee,
        }

    @api.model
    def _candidate_moves(self, company, as_of, partners=None):
        domain = [
            ("company_id", "=", company.id),
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("is_interest_invoice", "=", False),
            ("credit_disputed", "=", False),
            ("invoice_date_due", "<", as_of),
            "|", ("amount_residual", ">", 0),
            ("invoice_date_due", ">=", as_of - timedelta(days=400)),
        ]
        if partners:
            domain.append(("commercial_partner_id", "in", partners.commercial_partner_id.ids))
        return self.env["account.move"].sudo().search(domain, order="invoice_date_due, id")

    @api.model
    def _compute_charges(self, company, as_of, partners=None, policies=None):
        """List of line values (see _compute_for_move) for every chargeable invoice."""
        results = []
        policy_cache = {}
        for move in self._candidate_moves(company, as_of, partners):
            partner = move.commercial_partner_id
            if partner.id not in policy_cache:
                policy_cache[partner.id] = partner._credit_get_interest_policy(company)
            policy = policy_cache[partner.id]
            if not policy or not policy.active or (policies and policy not in policies):
                continue
            if policy.skip_individuals and not partner.is_company:
                continue
            vals = policy._compute_for_move(move, as_of)
            if vals:
                results.append(vals)
        return results

    @api.model
    def _create_interest_invoices(self, line_vals_list, invoice_date, post=False):
        """Group charges per customer, currency and policy into interest invoices."""
        groups = defaultdict(list)
        for vals in line_vals_list:
            groups[(vals["partner_id"], vals["currency_id"], vals["policy_id"])].append(vals)
        moves = self.env["account.move"]
        Line = self.env["account.interest.line"].sudo()
        for (partner_id, currency_id, policy_id), charges in groups.items():
            policy = self.browse(policy_id)
            invoice_lines = []
            for charge in charges:
                source = self.env["account.move"].browse(charge["source_move_id"])
                if charge["interest_amount"]:
                    invoice_lines.append(fields.Command.create({
                        "product_id": policy.product_id.id,
                        "name": _("Late payment interest on %(inv)s: %(start)s to %(end)s, %(days)s days "
                                  "at %(rate)s%%/yr on average balance %(base)s",
                                  inv=source.name, start=charge["date_from"] + timedelta(days=1),
                                  end=charge["date_to"], days=charge["days"],
                                  rate=round(charge["rate"], 4), base=charge["base_amount"]),
                        "quantity": 1.0,
                        "price_unit": charge["interest_amount"],
                        "tax_ids": [fields.Command.set(policy.product_id.taxes_id.filtered(
                            lambda t: t.company_id == policy.company_id).ids)],
                    }))
                if charge["fee_amount"]:
                    product = policy.fee_product_id or policy.product_id
                    invoice_lines.append(fields.Command.create({
                        "product_id": product.id,
                        "name": _("Late payment fee on %s", source.name),
                        "quantity": 1.0,
                        "price_unit": charge["fee_amount"],
                        "tax_ids": [fields.Command.set(product.taxes_id.filtered(
                            lambda t: t.company_id == policy.company_id).ids)],
                    }))
            move = self.env["account.move"].sudo().with_context(credit_control_skip=True).create({
                "move_type": "out_invoice",
                "partner_id": partner_id,
                "company_id": policy.company_id.id,
                "journal_id": policy.journal_id.id,
                "currency_id": currency_id,
                "invoice_date": invoice_date,
                "is_interest_invoice": True,
                "narration": policy.invoice_note,
                "invoice_line_ids": invoice_lines,
            })
            Line.create([dict(charge, interest_move_id=move.id) for charge in charges])
            moves |= move
        if post and moves:
            moves.with_context(credit_control_skip=True).action_post()
        return moves

    @api.model
    def _cron_run_interest(self):
        as_of = fields.Date.context_today(self)
        companies = self.sudo().search([("scheduled", "=", True)]).company_id
        for company in companies:
            policies = self.sudo().search([("company_id", "=", company.id), ("scheduled", "=", True)])
            for post in (True, False):
                selected = policies.filtered(lambda p: p.auto_post == post)
                if not selected:
                    continue
                charges = self.with_company(company)._compute_charges(company, as_of, policies=selected)
                self.with_company(company)._create_interest_invoices(charges, as_of, post=post)


class AccountInterestLine(models.Model):
    _name = "account.interest.line"
    _description = "Late-Payment Interest Charge"
    _order = "date_to desc, id desc"

    policy_id = fields.Many2one("account.interest.policy", required=True, ondelete="restrict")
    company_id = fields.Many2one("res.company", required=True)
    partner_id = fields.Many2one("res.partner", string="Customer", required=True, index=True)
    source_move_id = fields.Many2one(
        "account.move", string="Overdue Invoice", required=True, index=True, ondelete="cascade")
    interest_move_id = fields.Many2one(
        "account.move", string="Interest Invoice", index=True, ondelete="cascade")
    interest_move_state = fields.Selection(
        related="interest_move_id.state", store=True, string="Interest Invoice Status")
    currency_id = fields.Many2one("res.currency", required=True)
    date_from = fields.Date("Charged After", required=True,
                            help="Interest accrues for the days after this date.")
    date_to = fields.Date("Charged Through", required=True)
    days = fields.Integer()
    base_amount = fields.Monetary("Average Balance")
    rate = fields.Float("Annual Rate (%)", digits=(16, 4))
    interest_amount = fields.Monetary()
    fee_amount = fields.Monetary()
    amount = fields.Monetary(compute="_compute_amount", store=True)
    waived = fields.Boolean(readonly=True)
    waive_reason = fields.Char(readonly=True)

    @api.depends("interest_amount", "fee_amount")
    def _compute_amount(self):
        for line in self:
            line.amount = line.interest_amount + line.fee_amount

    def unlink(self):
        if any(line.interest_move_state == "posted" for line in self):
            raise UserError(_("Interest charges on posted invoices cannot be deleted; waive them instead."))
        return super().unlink()
