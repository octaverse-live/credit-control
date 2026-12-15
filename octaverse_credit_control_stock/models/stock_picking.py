from odoo import models

from odoo.addons.octaverse_credit_control.models.exceptions import CreditControlBlocked


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _credit_control_check(self):
        """Outgoing deliveries add no new exposure: they are blocked when the
        customer is already over limit, overdue past the hold days, or on hold."""
        self.ensure_one()
        if self.picking_type_code != "outgoing" or not self.partner_id:
            return None
        return self.partner_id.commercial_partner_id._credit_check(
            self.company_id, "delivery", 0.0, record=self)

    def button_validate(self):
        if (self.env.context.get("credit_control_interactive") and len(self) == 1
                and not self.env.context.get("credit_control_skip")):
            info = self._credit_control_check()
            if info:
                return self.env["account.credit.block.wizard"]._action_open(info)
        return super().button_validate()

    def _action_done(self):
        if not self.env.context.get("credit_control_skip"):
            for picking in self:
                info = picking._credit_control_check()
                if info:
                    raise CreditControlBlocked(info["message"])
        return super()._action_done()
