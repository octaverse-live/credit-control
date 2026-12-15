from odoo import _, api, fields, models
from odoo.exceptions import UserError

RETRY_METHODS = {
    "sale": "action_confirm",
    "invoice": "action_post",
    "delivery": "button_validate",
}


class AccountCreditBlockWizard(models.TransientModel):
    _name = "account.credit.block.wizard"
    _description = "Credit Control Block"

    partner_id = fields.Many2one("res.partner", readonly=True)
    company_id = fields.Many2one("res.company", readonly=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    action = fields.Selection(
        [("sale", "Sales Order Confirmation"), ("delivery", "Delivery Validation"),
         ("invoice", "Invoice Posting")], readonly=True)
    res_model = fields.Char(readonly=True)
    res_id = fields.Integer(readonly=True)
    credit_limit = fields.Monetary(readonly=True)
    exposure = fields.Monetary(readonly=True)
    amount = fields.Monetary("This Document", readonly=True)
    total = fields.Monetary("Exposure After", readonly=True)
    overdue_amount = fields.Monetary(readonly=True)
    oldest_overdue_move_id = fields.Many2one("account.move", string="Oldest Overdue Invoice", readonly=True)
    message = fields.Text(readonly=True)
    note = fields.Text("Justification")
    is_credit_manager = fields.Boolean(compute="_compute_is_credit_manager")
    pending_override_id = fields.Many2one("account.credit.override", compute="_compute_pending_override")

    def _compute_is_credit_manager(self):
        self.is_credit_manager = self.env.user.has_group("octaverse_credit_control.group_credit_manager")

    def _compute_pending_override(self):
        Override = self.env["account.credit.override"]
        for wizard in self:
            wizard.pending_override_id = Override.search([
                ("res_model", "=", wizard.res_model), ("res_id", "=", wizard.res_id),
                ("state", "=", "requested")], limit=1) if wizard.res_model else Override

    @api.model
    def _action_open(self, info):
        record = info.get("record")
        wizard = self.create({
            "partner_id": info["partner"].id,
            "company_id": info["company"].id,
            "action": info["action"],
            "res_model": record._name if record else False,
            "res_id": record.id if record else 0,
            "credit_limit": info["limit"],
            "exposure": info["exposure"],
            "amount": info["amount"],
            "total": info["total"],
            "overdue_amount": info["overdue_amount"],
            "oldest_overdue_move_id": info["oldest_overdue_move"].id or False,
            "message": info["message"],
        })
        return {
            "type": "ir.actions.act_window",
            "name": _("Blocked by Credit Control"),
            "res_model": self._name,
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }

    def _record(self):
        self.ensure_one()
        if not self.res_model or not self.res_id:
            raise UserError(_("The blocked document is no longer available."))
        return self.env[self.res_model].browse(self.res_id).exists()

    def _info(self):
        return {
            "partner": self.partner_id, "company": self.company_id, "action": self.action,
            "record": self._record(), "amount": self.amount, "exposure": self.exposure,
            "limit": self.credit_limit, "overdue_amount": self.overdue_amount, "message": self.message,
        }

    def action_request_override(self):
        self.ensure_one()
        if self.pending_override_id:
            raise UserError(_("An override is already pending for this document (%s).",
                              self.pending_override_id.name))
        if not self.note:
            raise UserError(_("Add a justification for the Credit Manager."))
        override = self.env["account.credit.override"]._create_from_block(self._info(), note=self.note)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success",
                "message": _("Override %s requested. Credit Managers have been notified.", override.name),
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    def action_approve_and_continue(self):
        """Credit Managers approve a single-use override and run the action again."""
        self.ensure_one()
        record = self._record()
        if self.pending_override_id:
            self.pending_override_id.action_approve()
        else:
            self.env["account.credit.override"]._create_from_block(
                self._info(), note=self.note or _("Approved from the block dialog."), approve=True)
        method = getattr(record.with_context(credit_control_interactive=True), RETRY_METHODS[self.action])
        result = method()
        return result if isinstance(result, dict) else {"type": "ir.actions.act_window_close"}

    def action_open_partner(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "res.partner",
            "res_id": self.partner_id.id,
            "view_mode": "form",
        }
