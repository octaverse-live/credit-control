from datetime import date, timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.octaverse_credit_control.models.exceptions import CreditControlBlocked

from .common import CreditControlCommon


@tagged("post_install", "-at_install")
class TestCreditLimit(CreditControlCommon):

    def test_01_block_then_override_then_block_again(self):
        """Limit 10,000, open AR 7,000, SO 4,000: blocked. After approval the same
        SO confirms; a second SO is blocked again."""
        self._invoice(7000.0)
        order = self._order(4)
        self.assertEqual(order.amount_total, 4000.0)
        with self.assertRaises(CreditControlBlocked):
            order.action_confirm()
        self.assertEqual(order.state, "draft")

        action = order.with_context(credit_control_interactive=True).action_confirm()
        self.assertEqual(action["res_model"], "account.credit.block.wizard")
        wizard = self.env["account.credit.block.wizard"].browse(action["res_id"])
        self.assertAlmostEqual(wizard.exposure, 7000.0)
        self.assertAlmostEqual(wizard.total, 11000.0)

        wizard.with_user(self.manager).note = "Strategic customer"
        wizard.with_user(self.manager).action_approve_and_continue()
        self.assertEqual(order.state, "sale")
        override = self.env["account.credit.override"].search([("res_id", "=", order.id)])
        self.assertEqual(override.state, "used")

        second = self._order(1)
        with self.assertRaises(CreditControlBlocked):
            second.action_confirm()

    def test_02_under_limit_confirms(self):
        self._invoice(5000.0)
        order = self._order(4)
        order.action_confirm()
        self.assertEqual(order.state, "sale")

    def test_03_overdue_hold_blocks_under_limit(self):
        """45 days overdue with a 30-day hold blocks even under the limit."""
        self.company.credit_overdue_hold_days = 30
        today = date.today()
        self._invoice(100.0, invoice_date=today - timedelta(days=60), due_date=today - timedelta(days=45))
        order = self._order(1)
        with self.assertRaises(CreditControlBlocked) as ctx:
            order.action_confirm()
        self.assertIn("Overdue", str(ctx.exception))

        # 20 days overdue only: allowed
        self.company.credit_overdue_hold_days = 50
        order.action_confirm()
        self.assertEqual(order.state, "sale")

    def test_04_manual_hold_blocks_even_in_warning_mode(self):
        self.company.credit_block_sale = False
        self.customer.with_company(self.company).with_user(self.manager).write(
            {"credit_hold": True, "credit_hold_reason": "Bounced check"})
        order = self._order(1)
        with self.assertRaises(CreditControlBlocked) as ctx:
            order.action_confirm()
        self.assertIn("Bounced check", str(ctx.exception))

    def test_05_warning_mode_does_not_block(self):
        self.company.credit_block_sale = False
        self._invoice(9500.0)
        order = self._order(4)
        order.action_confirm()
        self.assertEqual(order.state, "sale")

    def test_06_invoice_posting_block(self):
        self.company.write({"credit_block_sale": False, "credit_block_invoice": True})
        self._invoice(7000.0)
        draft = self._invoice(4000.0, post=False)
        with self.assertRaises(CreditControlBlocked):
            draft.action_post()
        self.assertEqual(draft.state, "draft")
        draft.unlink()  # drafts count in exposure: drop the blocked one
        small = self._invoice(2000.0, post=False)
        small.action_post()
        self.assertEqual(small.state, "posted")

    def test_07_draft_invoices_count_in_exposure(self):
        self._invoice(7000.0, post=False)
        order = self._order(4)
        with self.assertRaises(CreditControlBlocked):
            order.action_confirm()
        self.company.credit_include_draft_invoices = False
        order.action_confirm()
        self.assertEqual(order.state, "sale")

    def test_08_salesman_cannot_approve_or_self_approve(self):
        self._invoice(7000.0)
        order = self._order(4)
        info = order._credit_control_check()
        Override = self.env["account.credit.override"].with_user(self.salesman)
        override = Override._create_from_block(info, note="please")
        self.assertEqual(override.state, "requested")
        with self.assertRaises(AccessError):
            override.action_approve()
        with self.assertRaises(AccessError):
            override.write({"state": "approved"})
        with self.assertRaises(AccessError):
            Override._create_from_block(info, note="sneaky", approve=True)
        with self.assertRaises(AccessError):
            self.customer.with_user(self.salesman).write({"credit_hold": False})

    def test_09_reusable_override_with_validity(self):
        self._invoice(7000.0)
        self.env["account.credit.override"].with_user(self.manager).create({
            "partner_id": self.customer.id, "company_id": self.company.id,
            "single_use": False, "valid_until": date.today() + timedelta(days=7),
            "state": "approved",
        })
        first, second = self._order(4), self._order(4)
        first.action_confirm()
        second.action_confirm()
        self.assertEqual((first | second).mapped("state"), ["sale", "sale"])

    def test_10_status_snapshot(self):
        self._invoice(9000.0)
        self.env["account.credit.status"]._refresh_company(self.company)
        status = self.env["account.credit.status"].search([("partner_id", "=", self.customer.id)])
        self.assertEqual(status.status, "near")
        self.assertAlmostEqual(status.utilization, 90.0)
        self._invoice(2000.0)
        self.env["account.credit.status"]._refresh_company(self.company)
        self.assertEqual(status.status, "over")

    def test_11_banner_uses_category_limit(self):
        category = self.env["account.credit.category"].create({"name": "Trusted", "credit_limit": 25000.0})
        partner = self.env["res.partner"].create({"name": "Category Co", "vat": "12-0000001"})
        partner.with_company(self.company).credit_category_id = category
        self.company.account_credit_limit = 5000.0
        self._invoice(21000.0, partner=partner)
        order = self._order(7, partner=partner)
        self.assertIn("25,000.00", order.partner_credit_warning)
        self.assertNotIn("$\xa05,000.00", order.partner_credit_warning)
        with self.assertRaises(CreditControlBlocked):
            order.action_confirm()

    def test_12_refresh_button_from_list(self):
        """The list header button calls the method on a (possibly empty) recordset."""
        self._invoice(9000.0)
        Status = self.env["account.credit.status"]
        Status.browse().action_refresh()
        status = Status.search([("partner_id", "=", self.customer.id)])
        self.assertTrue(status)
        status.action_refresh()
