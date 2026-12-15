from odoo import api, fields, models

from .exceptions import CreditControlBlocked


class SaleOrder(models.Model):
    _inherit = "sale.order"

    surcharge_payment_method_line_id = fields.Many2one(
        "account.payment.method.line", string="Expected Payment Method",
        compute="_compute_surcharge_payment_method_line_id", store=True, readonly=False, precompute=True,
        domain="[('payment_type', '=', 'inbound'), ('company_id', '=', company_id)]",
        help="Used to apply payment-method surcharges. Carried to the invoice.")
    surcharge_disclosure = fields.Text(compute="_compute_surcharge_disclosure")

    @api.depends("partner_id")
    def _compute_surcharge_payment_method_line_id(self):
        for order in self:
            partner = order.partner_id.commercial_partner_id.with_company(order.company_id)
            order.surcharge_payment_method_line_id = partner.property_inbound_payment_method_line_id

    @api.depends("order_line.is_surcharge_line", "surcharge_payment_method_line_id")
    def _compute_surcharge_disclosure(self):
        Rule = self.env["account.surcharge.rule"]
        for order in self:
            rule = Rule.browse()
            if any(order.order_line.mapped("is_surcharge_line")):
                rule = Rule._find_rule(order.company_id, order.surcharge_payment_method_line_id, order.partner_id)
            order.surcharge_disclosure = rule.disclosure if rule else False

    # ------------------------------------------------------------------
    # Credit check on confirmation
    # ------------------------------------------------------------------
    def _credit_control_check(self):
        self.ensure_one()
        company = self.company_id
        currency = self.currency_id
        if (company.credit_allow_prepaid and self.amount_total
                and currency.compare_amounts(self.amount_paid, self.amount_total) >= 0):
            return None
        amount = self.amount_total / (self.currency_rate or 1.0)
        partner = (self.partner_invoice_id or self.partner_id).commercial_partner_id
        return partner._credit_check(company, "sale", amount, record=self)

    def action_confirm(self):
        if not self.env.context.get("credit_control_skip"):
            interactive = self.env.context.get("credit_control_interactive")
            for order in self.filtered(lambda o: o.state in ("draft", "sent")):
                info = order._credit_control_check()
                if info:
                    if interactive and len(self) == 1:
                        return self.env["account.credit.block.wizard"]._action_open(info)
                    raise CreditControlBlocked(info["message"])
        return super().action_confirm()

    # ------------------------------------------------------------------
    # Surcharges
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        if not self.env.context.get("credit_surcharge_updating"):
            orders._credit_update_surcharge()
        return orders

    def write(self, vals):
        res = super().write(vals)
        if ({"order_line", "surcharge_payment_method_line_id", "partner_id"} & set(vals)
                and not self.env.context.get("credit_surcharge_updating")):
            self._credit_update_surcharge()
        return res

    def _credit_update_surcharge(self):
        Rule = self.env["account.surcharge.rule"]
        for order in self.with_context(credit_surcharge_updating=True):
            if order.state not in ("draft", "sent"):
                continue
            surcharge_lines = order.order_line.filtered("is_surcharge_line")
            if not order.company_id.surcharge_enabled and not surcharge_lines:
                continue
            rule = Rule._find_rule(order.company_id, order.surcharge_payment_method_line_id, order.partner_id)
            base = sum(order.order_line.filtered(
                lambda line: not line.display_type and not line.is_surcharge_line).mapped("price_total"))
            amount = rule._compute_amount(base, order.currency_id, order.date_order) if rule else 0.0
            if not rule or order.currency_id.is_zero(amount):
                if surcharge_lines:
                    order.order_line = [fields.Command.unlink(line.id) for line in surcharge_lines]
                continue
            vals = {
                "product_id": rule.product_id.id,
                "name": rule.name,
                "product_uom_qty": 1.0,
                "price_unit": amount,
                "technical_price_unit": amount,
                "discount": 0.0,
                "tax_ids": [fields.Command.set(rule.tax_ids.ids)],
                "is_surcharge_line": True,
                "sequence": 99999,
            }
            if surcharge_lines:
                keep, extra = surcharge_lines[:1], surcharge_lines[1:]
                commands = []
                if (order.currency_id.compare_amounts(keep.price_unit, amount) != 0
                        or keep.product_id != rule.product_id or keep.tax_ids != rule.tax_ids):
                    commands.append(fields.Command.update(keep.id, vals))
                commands += [fields.Command.unlink(line.id) for line in extra]
                if commands:
                    order.order_line = commands
            else:
                order.order_line = [fields.Command.create(vals)]

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()
        if self.surcharge_payment_method_line_id:
            vals["preferred_payment_method_line_id"] = self.surcharge_payment_method_line_id.id
        return vals


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    is_surcharge_line = fields.Boolean(copy=False, readonly=True)

    def _compute_price_unit(self):
        # surcharge lines are priced by the rule, never by the pricelist
        surcharge_lines = self.filtered("is_surcharge_line")
        for line in surcharge_lines:
            line.price_unit = line.technical_price_unit
        return super(SaleOrderLine, self - surcharge_lines)._compute_price_unit()

    def _prepare_invoice_line(self, **optional_values):
        vals = super()._prepare_invoice_line(**optional_values)
        if self.is_surcharge_line:
            vals["is_surcharge_line"] = True
        return vals
