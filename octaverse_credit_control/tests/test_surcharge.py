from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import CreditControlCommon


@tagged("post_install", "-at_install")
class TestSurcharge(CreditControlCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.surcharge_enabled = True
        bank = cls.company_data["default_journal_bank"]
        cls.wire = bank.inbound_payment_method_line_ids[:1]
        cls.card = cls.env["account.payment.method.line"].create({
            "name": "Card",
            "journal_id": bank.id,
            "payment_method_id": cls.wire.payment_method_id.id,
        })
        cls.rule = cls.env["account.surcharge.rule"].create({
            "name": "Card surcharge 3%",
            "company_id": cls.company.id,
            "payment_method_line_ids": [Command.set(cls.card.ids)],
            "percent": 3.0,
        })

    def _surcharge_lines(self, record):
        lines = record.order_line if record._name == "sale.order" else record.invoice_line_ids
        return lines.filtered("is_surcharge_line")

    def test_01_invoice_surcharge_follows_payment_method(self):
        invoice = self._invoice(1000.0, post=False)
        invoice.preferred_payment_method_line_id = self.card
        self.assertAlmostEqual(self._surcharge_lines(invoice).price_unit, 30.0)
        self.assertAlmostEqual(invoice.amount_total, 1030.0)
        self.assertTrue(invoice.surcharge_disclosure)

        invoice.preferred_payment_method_line_id = self.wire
        self.assertFalse(self._surcharge_lines(invoice))
        self.assertAlmostEqual(invoice.amount_total, 1000.0)

    def test_02_maximum_percentage_enforced(self):
        with self.assertRaises(ValidationError):
            self.rule.percent = 3.5

    def test_03_exempt_and_b2b_only(self):
        self.customer.with_company(self.company).surcharge_exempt = True
        invoice = self._invoice(1000.0, post=False)
        invoice.preferred_payment_method_line_id = self.card
        self.assertFalse(self._surcharge_lines(invoice))
        self.customer.with_company(self.company).surcharge_exempt = False
        self.customer.vat = False
        self.rule.b2b_only = True
        invoice.preferred_payment_method_line_id = self.wire
        invoice.preferred_payment_method_line_id = self.card
        self.assertFalse(self._surcharge_lines(invoice))

    def test_04_register_payment_invoices_missing_surcharge(self):
        invoice = self._invoice(1000.0)
        wizard = self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=invoice.ids,
        ).create({"payment_method_line_id": self.card.id})
        self.assertTrue(wizard.surcharge_missing)
        self.assertAlmostEqual(wizard.surcharge_amount, 30.0)
        wizard.action_create_payments()
        surcharge_invoice = self.env["account.move"].search([
            ("partner_id", "=", self.customer.id), ("id", "!=", invoice.id),
            ("move_type", "=", "out_invoice")])
        self.assertAlmostEqual(surcharge_invoice.amount_total, 30.0)
        self.assertIn(invoice.payment_state, ("paid", "in_payment"))
        self.assertIn(surcharge_invoice.payment_state, ("paid", "in_payment"))

    def test_05_refund_keeps_surcharge_when_configured(self):
        self.company.surcharge_refund_policy = "keep"
        invoice = self._invoice(1000.0, post=False)
        invoice.preferred_payment_method_line_id = self.card
        invoice.action_post()
        refund = invoice._reverse_moves()
        self.assertFalse(self._surcharge_lines(refund))
        self.assertAlmostEqual(refund.amount_total, 1000.0)

        self.company.surcharge_refund_policy = "proportional"
        refund2 = invoice._reverse_moves()
        self.assertAlmostEqual(refund2.amount_total, 1030.0)

    def test_06_sales_order_surcharge_carried_to_invoice(self):
        order = self._order(1)
        order.surcharge_payment_method_line_id = self.card
        self.assertAlmostEqual(self._surcharge_lines(order).price_unit, 30.0)
        self.assertAlmostEqual(order.amount_total, 1030.0)
        order.action_confirm()
        invoice = order._create_invoices()
        self.assertEqual(invoice.preferred_payment_method_line_id, self.card)
        self.assertEqual(len(self._surcharge_lines(invoice)), 1, "no duplicate surcharge line")
        self.assertAlmostEqual(invoice.amount_total, 1030.0)
