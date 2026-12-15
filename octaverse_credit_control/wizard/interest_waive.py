from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError


class AccountInterestWaive(models.TransientModel):
    _name = "account.interest.waive"
    _description = "Waive Late-Payment Interest"

    move_id = fields.Many2one("account.move", required=True, readonly=True,
                              domain="[('is_interest_invoice', '=', True)]")
    reason = fields.Char(required=True)

    def action_waive(self):
        self.ensure_one()
        if not self.env.user.has_group("octaverse_credit_control.group_credit_manager"):
            raise AccessError(_("Only Credit Managers can waive interest."))
        move = self.move_id
        if not move.is_interest_invoice:
            raise UserError(_("Only interest invoices can be waived."))
        if move.state == "draft":
            # waived periods stay marked as charged, so later runs do not bill them again
            move.interest_line_ids.sudo().write({"waived": True, "waive_reason": self.reason})
            move.button_cancel()
            move.message_post(body=_("Interest invoice cancelled: %s", self.reason))
            return {"type": "ir.actions.act_window_close"}
        if move.state != "posted":
            raise UserError(_("This interest invoice is already cancelled."))
        reversal = move._reverse_moves(
            [{"ref": _("Waived: %s", self.reason), "invoice_date": fields.Date.context_today(self)}],
            cancel=True)
        move.interest_line_ids.sudo().write({"waived": True, "waive_reason": self.reason})
        move.message_post(body=_("Interest waived by %(user)s: %(reason)s",
                                 user=self.env.user.name, reason=self.reason))
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "res_id": reversal.id,
            "view_mode": "form",
        }
