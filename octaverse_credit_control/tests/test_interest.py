from datetime import date, timedelta

from odoo.tests import tagged

from .common import CreditControlCommon


@tagged("post_install", "-at_install")
class TestInterest(CreditControlCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Policy = cls.env["account.interest.policy"]
        cls.policy = cls.Policy.create({
            "name": "12% p.a., 10 grace days",
            "company_id": cls.company.id,
            "rate_type": "annual",
            "rate": 12.0,
            "grace_days": 10,
            "journal_id": cls.company_data["default_journal_sale"].id,
        })
        cls.customer.with_company(cls.company).interest_policy_id = cls.policy
        cls.due = date(2026, 9, 1)

    def _charges(self, as_of):
        return self.Policy._compute_charges(self.company, as_of, partners=self.customer)

    def test_01_simple_interest_and_idempotent_rerun(self):
        """1,000 overdue 30 days with 10 grace days: 1,000 x 12% x 20/365 = 6.58."""
        self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        as_of = self.due + timedelta(days=30)
        charges = self._charges(as_of)
        self.assertEqual(len(charges), 1)
        self.assertEqual(charges[0]["days"], 20)
        self.assertAlmostEqual(charges[0]["interest_amount"], 6.58)

        moves = self.Policy._create_interest_invoices(charges, as_of, post=True)
        self.assertEqual(moves.state, "posted")
        self.assertTrue(moves.is_interest_invoice)
        self.assertAlmostEqual(moves.amount_total, 6.58)

        self.assertEqual(self._charges(as_of), [], "re-running the same period charges nothing")
        later = self._charges(as_of + timedelta(days=10))
        self.assertEqual(later[0]["days"], 10)
        self.assertAlmostEqual(later[0]["interest_amount"], 3.29)

    def test_02_partial_payment_reduces_base(self):
        """500 paid on day 20: 10 days on 1,000 then 10 days on 500 = 4.93."""
        invoice = self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=invoice.ids,
        ).create({"amount": 500.0, "payment_date": self.due + timedelta(days=20)})._create_payments()
        charges = self._charges(self.due + timedelta(days=30))
        self.assertAlmostEqual(charges[0]["interest_amount"], 4.93)

    def test_03_fee_once_cap_and_minimum(self):
        self.policy.write({"fixed_fee": 25.0, "cap_type": "amount", "cap_value": 10.0})
        self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        as_of = self.due + timedelta(days=30)
        first = self._charges(as_of)
        self.assertAlmostEqual(first[0]["fee_amount"], 25.0)
        self.Policy._create_interest_invoices(first, as_of)
        second = self._charges(as_of + timedelta(days=30))
        self.assertEqual(second[0]["fee_amount"], 0.0, "fee is charged once per invoice")
        self.assertAlmostEqual(second[0]["interest_amount"], 10.0 - 6.58, msg="capped at 10 in total")

        self.policy.write({"fixed_fee": 0.0, "cap_type": "none", "min_amount": 5.0})
        self.assertEqual(self._charges(as_of + timedelta(days=10)), [],
                         "3.29 is below the 5.00 minimum: keep accruing")

    def test_04_grace_individuals_disputed(self):
        invoice = self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        self.assertEqual(self._charges(self.due + timedelta(days=10)), [], "still in grace period")
        invoice.credit_disputed = True
        self.assertEqual(self._charges(self.due + timedelta(days=30)), [], "disputed invoices are skipped")
        invoice.credit_disputed = False
        self.policy.skip_individuals = True
        self.customer.vat = False
        self.assertEqual(self._charges(self.due + timedelta(days=30)), [], "individuals are skipped")

    def test_05_waive_posted_interest(self):
        self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        as_of = self.due + timedelta(days=30)
        interest = self.Policy._create_interest_invoices(self._charges(as_of), as_of, post=True)
        wizard = self.env["account.interest.waive"].with_user(self.manager).create(
            {"move_id": interest.id, "reason": "Goodwill"})
        wizard.action_waive()
        self.assertIn(interest.payment_state, ("reversed", "paid"))
        self.assertTrue(interest.interest_line_ids.waived)
        self.assertEqual(self._charges(as_of), [], "a waived period is not charged again")

    def test_06_cancelled_draft_is_recharged(self):
        self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        as_of = self.due + timedelta(days=30)
        interest = self.Policy._create_interest_invoices(self._charges(as_of), as_of)
        interest.button_cancel()
        self.assertEqual(len(self._charges(as_of)), 1, "a cancelled interest invoice frees the period")

    def test_07_run_wizard(self):
        self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        run = self.env["account.interest.run"].with_user(self.manager).create(
            {"as_of": self.due + timedelta(days=30), "partner_ids": self.customer.ids})
        run.action_preview()
        self.assertAlmostEqual(run.total, 6.58)
        action = run.action_create_invoices()
        move = self.env["account.move"].browse(action["domain"][0][2])
        self.assertEqual(move.state, "draft")
        self.assertEqual(move.partner_id, self.customer)

    def test_08_legal_maximum_warning(self):
        self.company.interest_max_annual_rate = 10.0
        self.assertTrue(self.policy.exceeds_legal_max)
        self.policy.write({"rate_type": "monthly", "rate": 0.5})
        self.assertAlmostEqual(self.policy.annual_rate, 6.0)
        self.assertFalse(self.policy.exceeds_legal_max)

    def test_09_paid_on_time_is_never_charged(self):
        """An invoice settled before the grace period ends gets no interest and no fee."""
        self.policy.fixed_fee = 25.0
        invoice = self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=invoice.ids,
        ).create({"payment_date": self.due + timedelta(days=5)})._create_payments()
        self.assertEqual(self._charges(self.due + timedelta(days=60)), [])

    def test_10_scheduled_run_is_opt_in(self):
        self._invoice(1000.0, invoice_date=self.due, due_date=self.due)
        Line = self.env["account.interest.line"]
        self.Policy._cron_run_interest()
        self.assertFalse(Line.search([("partner_id", "=", self.customer.id)]), "not scheduled: nothing charged")
        self.policy.scheduled = True
        self.Policy._cron_run_interest()
        self.assertTrue(Line.search([("partner_id", "=", self.customer.id)]))
