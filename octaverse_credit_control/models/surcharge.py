from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class AccountSurchargeRule(models.Model):
    _name = "account.surcharge.rule"
    _description = "Payment-Method Surcharge Rule"
    _order = "sequence, id"

    name = fields.Char("Label on Documents", required=True, translate=True,
                       default=lambda self: _("Card payment surcharge"))
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    payment_method_line_ids = fields.Many2many(
        "account.payment.method.line", string="Payment Methods", required=True,
        domain="[('payment_type', '=', 'inbound'), ('company_id', '=', company_id)]")
    percent = fields.Float("Percentage (%)", digits=(16, 4))
    fixed_amount = fields.Monetary("Fixed Amount")
    max_amount = fields.Monetary("Maximum Surcharge", help="0 means no maximum.")
    b2b_only = fields.Boolean(
        "Companies Only",
        help="Only surcharge customers Odoo treats as companies (since Odoo 20: contacts with a tax ID).")
    country_ids = fields.Many2many(
        "res.country", string="Customer Countries", help="Leave empty for all countries.")
    product_id = fields.Many2one(
        "product.product", required=True, string="Surcharge Product",
        default=lambda self: self.env.ref("octaverse_credit_control.product_surcharge", raise_if_not_found=False))
    tax_ids = fields.Many2many(
        "account.tax", string="Taxes on Surcharge", domain="[('type_tax_use', '=', 'sale')]",
        help="Leave empty if surcharges are not taxed where you sell.")
    disclosure = fields.Text(
        translate=True,
        default=lambda self: _("A surcharge applies when paying with this payment method."),
        help="Shown on quotations and invoices that carry the surcharge.")

    @api.constrains("percent", "fixed_amount", "max_amount", "company_id")
    def _check_amounts(self):
        for rule in self:
            if rule.percent < 0 or rule.fixed_amount < 0 or rule.max_amount < 0:
                raise ValidationError(_("Surcharge amounts cannot be negative."))
            legal_max = rule.company_id.surcharge_max_percent
            if legal_max and rule.percent > legal_max:
                raise ValidationError(_(
                    "Surcharge %(rule)s (%(pct)s%%) exceeds the company maximum of %(max)s%%.",
                    rule=rule.name, pct=rule.percent, max=legal_max))

    @api.model
    def _find_rule(self, company, method_line, partner):
        if not (company.surcharge_enabled and method_line and partner):
            return self.browse()
        commercial = partner.commercial_partner_id
        if commercial.with_company(company).sudo().surcharge_exempt:
            return self.browse()
        for rule in self.sudo().search([("company_id", "=", company.id),
                                        ("payment_method_line_ids", "in", method_line.ids)]):
            if rule.b2b_only and not commercial.is_company:
                continue
            if rule.country_ids and commercial.country_id not in rule.country_ids:
                continue
            return rule
        return self.browse()

    def _compute_amount(self, base, currency, date=None):
        """Surcharge on `base` (in `currency`)."""
        self.ensure_one()
        company = self.company_id
        convert = lambda value: company.currency_id._convert(  # noqa: E731
            value, currency, company, date or fields.Date.context_today(self))
        amount = base * self.percent / 100.0 + convert(self.fixed_amount)
        if self.max_amount:
            amount = min(amount, convert(self.max_amount))
        return currency.round(max(amount, 0.0))
