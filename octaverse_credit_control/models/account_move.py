from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import formatLang

from .exceptions import CreditControlBlocked

SURCHARGE_TRIGGERS = {"preferred_payment_method_line_id", "invoice_line_ids", "line_ids", "partner_id"}


class AccountMove(models.Model):
    _inherit = "account.move"

    is_interest_invoice = fields.Boolean(readonly=True, copy=False, index=True)
    interest_line_ids = fields.One2many(
        "account.interest.line", "interest_move_id", string="Interest Charges", readonly=True)
    interest_charged_line_ids = fields.One2many(
        "account.interest.line", "source_move_id", string="Interest Charged on This Invoice", readonly=True)
    interest_charge_count = fields.Integer(
        compute="_compute_interest_charge_count", compute_sudo=True,
        help="Interest charges on or from this invoice (computed without access rights, "
        "so the invoice form works for users who cannot read interest records).")
    credit_disputed = fields.Boolean(
        "Disputed", copy=False, tracking=True,
        help="Disputed invoices accrue no late-payment interest.")
    surcharge_disclosure = fields.Text(compute="_compute_surcharge_disclosure")

    @api.depends("interest_line_ids", "interest_charged_line_ids")
    def _compute_interest_charge_count(self):
        for move in self:
            move.interest_charge_count = len(move.interest_line_ids | move.interest_charged_line_ids)

    @api.depends("invoice_line_ids.is_surcharge_line", "preferred_payment_method_line_id")
    def _compute_surcharge_disclosure(self):
        Rule = self.env["account.surcharge.rule"]
        for move in self:
            rule = Rule.browse()
            if move.is_sale_document(include_receipts=False) and any(move.invoice_line_ids.mapped("is_surcharge_line")):
                rule = Rule._find_rule(move.company_id, move.preferred_payment_method_line_id, move.partner_id)
            move.surcharge_disclosure = rule.disclosure if rule else False

    @api.model
    def _build_credit_warning_message(self, record, current_amount=0.0, exclude_current=False, exclude_amount=0.0):
        """Native banner, but with the effective limit when a credit category sets it."""
        partner = record.partner_id.commercial_partner_id
        company = record.company_id
        if not partner or not company.account_use_credit_limit:
            return super()._build_credit_warning_message(
                record, current_amount=current_amount, exclude_current=exclude_current, exclude_amount=exclude_amount)
        limit = partner._credit_get_limit(company)
        native_limit = partner.with_company(company).credit_limit
        if company.currency_id.compare_amounts(limit, native_limit) == 0:
            return super()._build_credit_warning_message(
                record, current_amount=current_amount, exclude_current=exclude_current, exclude_amount=exclude_amount)
        partner = partner.with_company(company)
        credit_to_invoice = partner.credit_to_invoice - exclude_amount
        total_credit = partner.credit + credit_to_invoice + current_amount
        if not limit or company.currency_id.compare_amounts(total_credit, limit) <= 0:
            return ""
        fmt = lambda value: formatLang(self.env, value, currency_obj=company.currency_id)  # noqa: E731
        msg = _("%(partner_name)s has reached its credit limit of: %(credit_limit)s (category %(category)s)",
                partner_name=partner.name, credit_limit=fmt(limit), category=partner.credit_category_id.name)
        return msg + "\n" + _("Total amount due (including sales orders and this document): %(total_credit)s",
                              total_credit=fmt(total_credit))

    # ------------------------------------------------------------------
    # Credit check on posting
    # ------------------------------------------------------------------
    def _credit_control_check(self):
        self.ensure_one()
        if self.move_type != "out_invoice" or self.is_interest_invoice or not self.commercial_partner_id:
            return None
        amount = self.amount_total_signed - self._get_partner_credit_warning_exclude_amount()
        return self.commercial_partner_id._credit_check(
            self.company_id, "invoice", amount, record=self, exclude_moves=self)

    def action_post(self):
        if (self.env.context.get("credit_control_interactive") and len(self) == 1
                and not self.env.context.get("credit_control_skip")):
            info = self._credit_control_check()
            if info:
                return self.env["account.credit.block.wizard"]._action_open(info)
        return super().action_post()

    def _post(self, soft=True):
        if not self.env.context.get("credit_control_skip"):
            for move in self.filtered(lambda m: m.move_type == "out_invoice" and m.state == "draft"):
                move._credit_update_surcharge()
                info = move._credit_control_check()
                if info:
                    raise CreditControlBlocked(info["message"])
        return super()._post(soft)

    # ------------------------------------------------------------------
    # Surcharges
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        if not self.env.context.get("credit_surcharge_updating"):
            moves.filtered(lambda m: m.move_type == "out_invoice" and m.state == "draft")._credit_update_surcharge()
        return moves

    def write(self, vals):
        res = super().write(vals)
        if SURCHARGE_TRIGGERS & set(vals) and not self.env.context.get("credit_surcharge_updating"):
            self.filtered(lambda m: m.move_type == "out_invoice" and m.state == "draft")._credit_update_surcharge()
        return res

    def _credit_update_surcharge(self):
        """Add, update or remove the surcharge line from the preferred payment method."""
        Rule = self.env["account.surcharge.rule"]
        for move in self.with_context(credit_surcharge_updating=True):
            if move.state != "draft" or move.move_type != "out_invoice" or move.is_interest_invoice:
                continue
            lines = move.invoice_line_ids
            if any(lines.sale_line_ids.mapped("is_surcharge_line")):
                continue  # surcharge already carried over from the sales order
            surcharge_lines = lines.filtered("is_surcharge_line")
            if not move.company_id.surcharge_enabled and not surcharge_lines:
                continue
            rule = Rule._find_rule(move.company_id, move.preferred_payment_method_line_id, move.partner_id)
            base_lines = lines.filtered(lambda line: line.display_type == "product" and not line.is_surcharge_line)
            base = sum(base_lines.mapped("price_total"))
            amount = rule._compute_amount(base, move.currency_id, move.invoice_date) if rule else 0.0
            if not rule or move.currency_id.is_zero(amount):
                if surcharge_lines:
                    move.invoice_line_ids = [fields.Command.unlink(line.id) for line in surcharge_lines]
                continue
            vals = {
                "product_id": rule.product_id.id,
                "name": rule.name,
                "quantity": 1.0,
                "price_unit": amount,
                "discount": 0.0,
                "tax_ids": [fields.Command.set(rule.tax_ids.ids)],
                "is_surcharge_line": True,
            }
            if surcharge_lines:
                keep, extra = surcharge_lines[:1], surcharge_lines[1:]
                if (move.currency_id.compare_amounts(keep.price_unit, amount) != 0
                        or keep.product_id != rule.product_id or keep.tax_ids != rule.tax_ids):
                    commands = [fields.Command.update(keep.id, vals)]
                else:
                    commands = []
                commands += [fields.Command.unlink(line.id) for line in extra]
                if commands:
                    move.invoice_line_ids = commands
            else:
                move.invoice_line_ids = [fields.Command.create(vals)]

    def _reverse_moves(self, default_values_list=None, cancel=False):
        reversals = super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)
        for reversal in reversals.filtered(lambda m: m.state == "draft" and m.move_type == "out_refund"):
            if reversal.company_id.surcharge_refund_policy == "keep":
                surcharge_lines = reversal.invoice_line_ids.filtered("is_surcharge_line")
                if surcharge_lines:
                    reversal.with_context(credit_surcharge_updating=True).invoice_line_ids = [
                        fields.Command.unlink(line.id) for line in surcharge_lines]
        return reversals

    # ------------------------------------------------------------------
    # Interest
    # ------------------------------------------------------------------
    def action_waive_interest(self):
        self.ensure_one()
        if not self.env.user.has_group("octaverse_credit_control.group_credit_manager"):
            raise AccessError(_("Only Credit Managers can waive interest."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Waive Interest"),
            "res_model": "account.interest.waive",
            "view_mode": "form",
            "target": "new",
            "context": {"default_move_id": self.id},
        }

    def action_open_interest_lines(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Interest Charges"),
            "res_model": "account.interest.line",
            "view_mode": "list,form",
            "domain": ["|", ("interest_move_id", "=", self.id), ("source_move_id", "=", self.id)],
        }


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    is_surcharge_line = fields.Boolean(copy=True, readonly=True)
