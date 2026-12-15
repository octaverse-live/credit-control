from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from .res_partner import ACTIONS

MANAGER_GROUP = "octaverse_credit_control.group_credit_manager"


class AccountCreditOverride(models.Model):
    _name = "account.credit.override"
    _description = "Credit Control Override"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(required=True, readonly=True, copy=False, default=lambda self: _("New"))
    partner_id = fields.Many2one(
        "res.partner", string="Customer", required=True, index=True, tracking=True,
        domain="[('parent_id', '=', False)]")
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    action = fields.Selection(
        [("sale", "Sales Order Confirmation"), ("delivery", "Delivery Validation"),
         ("invoice", "Invoice Posting")], string="Blocked Action")
    res_model = fields.Char("Document Model", readonly=True)
    res_id = fields.Many2oneReference("Document ID", model_field="res_model", readonly=True)
    document_ref = fields.Reference(
        selection="_selection_document_ref", compute="_compute_document_ref", string="Document")
    amount = fields.Monetary("Document Amount", readonly=True)
    exposure = fields.Monetary("Exposure at Request", readonly=True)
    credit_limit = fields.Monetary("Limit at Request", readonly=True)
    overdue_amount = fields.Monetary("Overdue at Request", readonly=True)
    reasons = fields.Text("Block Reasons", readonly=True)
    request_note = fields.Text("Justification")
    requested_by_id = fields.Many2one("res.users", default=lambda self: self.env.user, readonly=True)
    state = fields.Selection(
        [("requested", "Requested"), ("approved", "Approved"), ("rejected", "Rejected"),
         ("used", "Used"), ("expired", "Expired")],
        default="requested", required=True, tracking=True, readonly=True)
    single_use = fields.Boolean(
        default=True,
        help="Single-use overrides apply to one document action only. Otherwise "
        "the override applies to every blocked action for this customer until "
        "the validity date.")
    valid_until = fields.Date(tracking=True)
    approver_id = fields.Many2one("res.users", readonly=True, tracking=True)
    approved_on = fields.Datetime(readonly=True)
    decision_note = fields.Text()

    @api.model
    def _selection_document_ref(self):
        return [("sale.order", "Sales Order"), ("account.move", "Invoice"),
                ("stock.picking", "Delivery")]

    @api.depends("res_model", "res_id")
    def _compute_document_ref(self):
        valid = {key for key, _label in self._selection_document_ref()}
        for override in self:
            if override.res_model in valid and override.res_id and override.res_model in self.env:
                override.document_ref = f"{override.res_model},{override.res_id}"
            else:
                override.document_ref = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("state", "requested") != "requested" and not self.env.su:
                self._check_manager()
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("account.credit.override") or _("New")
            if vals.get("partner_id"):
                vals["partner_id"] = self.env["res.partner"].browse(vals["partner_id"]).commercial_partner_id.id
        overrides = super().create(vals_list)
        for override in overrides.filtered(lambda o: o.state == "requested"):
            override._notify_managers()
        return overrides

    def write(self, vals):
        protected = {"state", "approver_id", "approved_on", "valid_until", "single_use",
                     "partner_id", "company_id", "res_model", "res_id"}
        if protected & set(vals) and not self.env.su:
            self._check_manager()
        return super().write(vals)

    def _notify_managers(self):
        self.ensure_one()
        group = self.env.ref(MANAGER_GROUP, raise_if_not_found=False)
        managers = group.sudo().user_ids.filtered(lambda u: u.active and self.company_id in u.company_ids) if group else []
        note = _("Credit override requested for %(partner)s by %(user)s.",
                 partner=self.partner_id.display_name, user=self.requested_by_id.name)
        for manager in managers[:10]:
            self.sudo().activity_schedule(
                "mail.mail_activity_data_todo", user_id=manager.id,
                summary=_("Approve credit override"), note=note)

    def _check_manager(self):
        if not self.env.user.has_group(MANAGER_GROUP):
            raise AccessError(_("Only Credit Managers can approve or reject credit overrides."))

    def action_approve(self):
        self._check_manager()
        for override in self:
            if override.state != "requested":
                raise UserError(_("Only requested overrides can be approved."))
            if not override.single_use and not override.valid_until:
                raise UserError(_("A reusable override needs a validity date."))
        self.write({"state": "approved", "approver_id": self.env.uid,
                    "approved_on": fields.Datetime.now()})
        self.activity_feedback(["mail.mail_activity_data_todo"])
        return True

    def action_reject(self):
        self._check_manager()
        self.filtered(lambda o: o.state == "requested").write(
            {"state": "rejected", "approver_id": self.env.uid})
        self.activity_unlink(["mail.mail_activity_data_todo"])
        return True

    @api.model
    def _find_valid(self, partner, company, record=None):
        today = fields.Date.context_today(self)
        base = [("partner_id", "=", partner.commercial_partner_id.id),
                ("company_id", "=", company.id), ("state", "=", "approved"),
                "|", ("valid_until", "=", False), ("valid_until", ">=", today)]
        if record:
            override = self.search(base + [("res_model", "=", record._name),
                                           ("res_id", "=", record.id)], limit=1)
            if override:
                return override
        return self.search(base + [("single_use", "=", False)], limit=1)

    def _consume(self, record=None):
        for override in self.filtered("single_use"):
            override.state = "used"
            if record:
                override.message_post(body=_("Override used on %s.", record.display_name))

    @api.model
    def _cron_expire(self):
        today = fields.Date.context_today(self)
        self.sudo().search([("state", "in", ("requested", "approved")),
                     ("valid_until", "!=", False), ("valid_until", "<", today)]).write({"state": "expired"})

    @api.model
    def _create_from_block(self, info, note=None, approve=False):
        record = info.get("record")
        vals = {
            "partner_id": info["partner"].id,
            "company_id": info["company"].id,
            "action": info["action"] if info["action"] in ACTIONS else False,
            "res_model": record._name if record else False,
            "res_id": record.id if record else False,
            "amount": info["amount"],
            "exposure": info["exposure"],
            "credit_limit": info["limit"],
            "overdue_amount": info["overdue_amount"],
            "reasons": info["message"],
            "request_note": note,
            "state": "approved" if approve else "requested",
        }
        if approve:
            self._check_manager()
            vals.update(approver_id=self.env.uid, approved_on=fields.Datetime.now())
        return self.create(vals)
