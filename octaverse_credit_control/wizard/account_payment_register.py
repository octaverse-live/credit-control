from odoo import api, fields, models


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    surcharge_rule_id = fields.Many2one("account.surcharge.rule", compute="_compute_surcharge")
    surcharge_amount = fields.Monetary(compute="_compute_surcharge", currency_field="currency_id")
    surcharge_missing = fields.Boolean(compute="_compute_surcharge")
    create_surcharge_invoice = fields.Boolean(
        "Invoice the Surcharge", default=True,
        help="Create and post a surcharge invoice and include it in this payment.")

    @api.depends("payment_method_line_id", "amount", "line_ids", "partner_id", "payment_type", "can_edit_wizard")
    def _compute_surcharge(self):
        Rule = self.env["account.surcharge.rule"]
        for wizard in self:
            rule = Rule.browse()
            moves = wizard.line_ids.move_id
            if (wizard.payment_type == "inbound" and wizard.can_edit_wizard and moves
                    and all(m.move_type == "out_invoice" for m in moves)
                    and not any(moves.invoice_line_ids.mapped("is_surcharge_line"))):
                rule = Rule._find_rule(wizard.company_id, wizard.payment_method_line_id, wizard.partner_id)
            amount = rule._compute_amount(wizard.amount, wizard.currency_id, wizard.payment_date) if rule else 0.0
            wizard.surcharge_rule_id = rule
            wizard.surcharge_amount = amount
            wizard.surcharge_missing = bool(rule) and not wizard.currency_id.is_zero(amount)

    def action_create_payments(self):
        if not (len(self) == 1 and self.surcharge_missing and self.create_surcharge_invoice):
            return super().action_create_payments()
        rule = self.surcharge_rule_id
        surcharge_invoice = self.env["account.move"].with_context(
            credit_control_skip=True, credit_surcharge_updating=True).create({
                "move_type": "out_invoice",
                "partner_id": self.partner_id.id,
                "company_id": self.company_id.id,
                "currency_id": self.currency_id.id,
                "invoice_date": self.payment_date,
                "preferred_payment_method_line_id": self.payment_method_line_id.id,
                "invoice_origin": ", ".join(self.line_ids.move_id.mapped("name")),
                "invoice_line_ids": [fields.Command.create({
                    "product_id": rule.product_id.id,
                    "name": rule.name,
                    "quantity": 1.0,
                    "price_unit": self.surcharge_amount,
                    "tax_ids": [fields.Command.set(rule.tax_ids.ids)],
                    "is_surcharge_line": True,
                })],
            })
        surcharge_invoice.with_context(credit_control_skip=True).action_post()
        receivable = surcharge_invoice.line_ids.filtered(
            lambda line: line.account_type == "asset_receivable")
        new_wizard = self.with_context(
            active_model="account.move.line", active_ids=(self.line_ids | receivable).ids,
        ).create({
            "journal_id": self.journal_id.id,
            "payment_method_line_id": self.payment_method_line_id.id,
            "payment_date": self.payment_date,
            "communication": self.communication,
            "group_payment": True,
        })
        new_wizard.amount = self.amount + surcharge_invoice.amount_total
        new_wizard.create_surcharge_invoice = False
        return new_wizard.action_create_payments()
