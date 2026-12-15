from odoo import _, api, fields, models
from odoo.exceptions import UserError


class AccountInterestRun(models.TransientModel):
    _name = "account.interest.run"
    _description = "Run Late-Payment Interest"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    as_of = fields.Date("Charge Through", required=True, default=fields.Date.context_today)
    partner_ids = fields.Many2many("res.partner", string="Customers", help="Leave empty for all customers.")
    policy_ids = fields.Many2many("account.interest.policy", string="Policies",
                                  help="Leave empty for all policies.")
    post = fields.Boolean("Post Invoices", help="Otherwise interest invoices are created as drafts.")
    line_ids = fields.One2many("account.interest.run.line", "run_id", string="Preview")
    state = fields.Selection([("draft", "Draft"), ("preview", "Preview")], default="draft")
    total = fields.Float(compute="_compute_total")

    @api.depends("line_ids.amount")
    def _compute_total(self):
        for run in self:
            run.total = sum(run.line_ids.mapped("amount"))

    def action_preview(self):
        self.ensure_one()
        charges = self.env["account.interest.policy"].with_company(self.company_id)._compute_charges(
            self.company_id, self.as_of, partners=self.partner_ids or None, policies=self.policy_ids or None)
        self.line_ids = [fields.Command.clear()] + [fields.Command.create(vals) for vals in charges]
        self.state = "preview"
        return self._reopen()

    def action_create_invoices(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(_("Nothing to charge. Run the preview first."))
        charges = [line._to_charge_vals() for line in self.line_ids]
        moves = self.env["account.interest.policy"].with_company(self.company_id)._create_interest_invoices(
            charges, self.as_of, post=self.post)
        return {
            "type": "ir.actions.act_window",
            "name": _("Interest Invoices"),
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("id", "in", moves.ids)],
        }

    def _reopen(self):
        return {
            "type": "ir.actions.act_window",
            "name": _("Charge Late Interest"),
            "context": {"dialog_size": "extra-large"},
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }


class AccountInterestRunLine(models.TransientModel):
    _name = "account.interest.run.line"
    _description = "Late-Payment Interest Preview Line"

    run_id = fields.Many2one("account.interest.run", required=True, ondelete="cascade")
    policy_id = fields.Many2one("account.interest.policy", readonly=True)
    company_id = fields.Many2one("res.company", readonly=True)
    partner_id = fields.Many2one("res.partner", string="Customer", readonly=True)
    source_move_id = fields.Many2one("account.move", string="Overdue Invoice", readonly=True)
    currency_id = fields.Many2one("res.currency", readonly=True)
    date_from = fields.Date("Charged After", readonly=True)
    date_to = fields.Date("Charged Through", readonly=True)
    days = fields.Integer(readonly=True)
    base_amount = fields.Monetary("Average Balance", readonly=True)
    rate = fields.Float("Annual Rate (%)", digits=(16, 4), readonly=True)
    interest_amount = fields.Monetary(readonly=True)
    fee_amount = fields.Monetary(readonly=True)
    amount = fields.Monetary(compute="_compute_amount")

    @api.depends("interest_amount", "fee_amount")
    def _compute_amount(self):
        for line in self:
            line.amount = line.interest_amount + line.fee_amount

    def _to_charge_vals(self):
        self.ensure_one()
        return {
            "policy_id": self.policy_id.id, "company_id": self.company_id.id,
            "partner_id": self.partner_id.id, "source_move_id": self.source_move_id.id,
            "currency_id": self.currency_id.id, "date_from": self.date_from, "date_to": self.date_to,
            "days": self.days, "base_amount": self.base_amount, "rate": self.rate,
            "interest_amount": self.interest_amount, "fee_amount": self.fee_amount,
        }
