from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestQuoteTracking(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write({"quote_lost_reason_required": True, "quote_followup_days": 3, "quote_expire_cancel_days": 0})
        cls.customer = cls.env["res.partner"].create({"name": "Harbor Point Dental", "email": "ap@harbor.example"})
        cls.product = cls.env["product.product"].create({"name": "Standing Desk", "list_price": 500, "type": "consu"})
        cls.reason_price = cls.env.ref("octaverse_quote_tracking.lost_reason_price")
        cls.reason_competitor = cls.env.ref("octaverse_quote_tracking.lost_reason_competitor")
        cls.reason_duplicate = cls.env.ref("octaverse_quote_tracking.lost_reason_duplicate")

    def _quote(self, qty=2):
        return self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": qty, "price_unit": 500,
                                          "tax_ids": [Command.clear()]})],
        })

    def _send(self, order):
        order.with_context(mark_so_as_sent=True).message_post(
            body="Your quotation", partner_ids=self.customer.ids, message_type="comment",
            subtype_xmlid="mail.mt_comment")

    def _lose(self, orders, reason, note=False):
        wiz = self.env["sale.quote.lost"].create({"order_ids": [Command.set(orders.ids)],
                                                 "lost_reason_id": reason.id if reason else False,
                                                 "lost_note": note})
        return wiz.action_mark_lost()

    def test_01_new_quote_is_open(self):
        order = self._quote()
        self.assertEqual(order.quote_outcome, "open")
        self.assertTrue(order.quote_date)
        self.assertFalse(order.quote_sent_date)

    def test_02_send_and_resend(self):
        order = self._quote()
        self._send(order)
        self.assertEqual(order.state, "sent")
        self.assertTrue(order.quote_sent_date)
        self.assertEqual(order.quote_send_count, 1)
        self.assertEqual(order.quote_first_amount, 1000)
        order.order_line.product_uom_qty = 3
        self._send(order)
        self.assertEqual(order.quote_send_count, 2)
        self.assertEqual(order.quote_first_amount, 1000, "first amount is kept")

    def test_03_mark_as_sent_button(self):
        order = self._quote()
        order.action_quotation_sent()
        self.assertTrue(order.quote_sent_date)
        self.assertEqual(order.quote_send_count, 1)

    def test_04_confirm_quoted(self):
        order = self._quote()
        self._send(order)
        order.quote_sent_date = fields.Datetime.now() - timedelta(days=5)
        order.order_line.product_uom_qty = 3
        order.action_confirm()
        self.assertEqual(order.order_path, "quoted")
        self.assertEqual(order.quote_outcome, "won")
        self.assertAlmostEqual(order.days_to_convert, 5.0, delta=0.05)
        self.assertEqual(order.quote_change_amount, 500)
        self.assertTrue(order.date_confirmed)

    def test_05_confirm_direct(self):
        order = self._quote()
        order.action_confirm()
        self.assertEqual(order.order_path, "direct")
        self.assertEqual(order.days_to_convert, 0)

    def test_06_quoted_outside_odoo_and_signed(self):
        order = self._quote()
        order.quote_external = True
        order.action_confirm()
        self.assertEqual(order.order_path, "quoted")
        order2 = self._quote()
        order2.signed_on = fields.Datetime.now()
        order2.action_confirm()
        self.assertEqual(order2.order_path, "quoted")

    def test_07_mark_lost_with_reason(self):
        order = self._quote()
        self._send(order)
        self._lose(order, self.reason_price, "8% over budget")
        self.assertEqual(order.state, "cancel")
        self.assertEqual(order.quote_outcome, "lost")
        self.assertEqual(order.lost_reason_id, self.reason_price)
        self.assertEqual(order.lost_note, "8% over budget")
        self.assertTrue(order.lost_date)

    def test_08_reason_and_note_required(self):
        order = self._quote()
        with self.assertRaisesRegex(UserError, "Choose why"):
            self._lose(order, False)
        with self.assertRaisesRegex(UserError, "Add details"):
            self._lose(order, self.reason_competitor)
        self._lose(order, self.reason_competitor, "Lost to Acme")
        self.assertEqual(order.quote_outcome, "lost")

    def test_09_plain_cancel_is_lost_without_reason(self):
        order = self._quote()
        order.action_cancel()
        self.assertEqual(order.quote_outcome, "lost")
        self.assertFalse(order.lost_reason_id)

    def test_10_duplicate_excluded_and_reopen(self):
        order = self._quote()
        self._lose(order, self.reason_duplicate)
        self.assertEqual(order.quote_outcome, "excluded")
        self.env.flush_all()
        self.assertFalse(self.env["sale.quote.analysis"].search([("order_id", "=", order.id)]))
        order.action_draft()
        self.assertEqual(order.quote_outcome, "open")
        self.assertFalse(order.lost_reason_id)

    def test_11_expiry_and_auto_cancel(self):
        order = self._quote()
        self._send(order)
        order.validity_date = fields.Date.today() - timedelta(days=2)
        self.env["sale.order"]._cron_quote_lifecycle()
        self.assertEqual(order.quote_outcome, "expired")
        self.assertEqual(order.state, "sent")
        self.company.quote_expire_cancel_days = 1
        self.env["sale.order"]._cron_quote_lifecycle()
        self.assertEqual(order.state, "cancel")
        self.assertEqual(order.quote_outcome, "expired")
        self.assertEqual(order.lost_reason_id, self.env.ref("octaverse_quote_tracking.lost_reason_expired"))

    def test_12_resend_reopens_expired(self):
        order = self._quote()
        self._send(order)
        order.validity_date = fields.Date.today() - timedelta(days=1)
        self.env["sale.order"]._cron_quote_lifecycle()
        self.assertEqual(order.quote_outcome, "expired")
        order.validity_date = fields.Date.today() + timedelta(days=30)
        self._send(order)
        self.assertEqual(order.quote_outcome, "open")

    def test_13_followup_activity_once(self):
        order = self._quote()
        self._send(order)
        order.quote_sent_date = fields.Datetime.now() - timedelta(days=4)
        order.activity_ids.unlink()
        self.env["sale.order"]._cron_quote_lifecycle()
        acts = order.activity_ids.filtered(lambda a: a.summary == "Follow up on quotation")
        self.assertEqual(len(acts), 1)
        self.assertTrue(order.quote_followup_date)
        acts.unlink()
        self.env["sale.order"]._cron_quote_lifecycle()
        self.assertFalse(order.activity_ids, "only one follow-up per quotation")

    def test_14_followup_closed_on_confirm(self):
        order = self._quote()
        self._send(order)
        order.quote_sent_date = fields.Datetime.now() - timedelta(days=4)
        order.activity_ids.unlink()
        self.env["sale.order"]._cron_quote_lifecycle()
        self.assertTrue(order.activity_ids)
        order.action_confirm()
        self.assertFalse(order.activity_ids)

    def test_15_analysis_win_rate(self):
        won = self._quote()
        self._send(won)
        won.action_confirm()
        lost = self._quote()
        self._send(lost)
        self._lose(lost, self.reason_price)
        direct = self._quote()
        direct.action_confirm()
        opened = self._quote()
        self._send(opened)
        self.env.flush_all()
        ids = (won | lost | direct | opened).ids
        [(win, direct_share, nbr, amount_won, amount_lost)] = self.env["sale.quote.analysis"]._read_group(
            [("order_id", "in", ids)], [],
            ["win_rate:avg", "direct_share:avg", "nbr:sum", "amount_won:sum", "amount_lost:sum"])
        self.assertAlmostEqual(win, 50.0, places=1, msg="1 won / 2 decided sent quotations; direct orders excluded")
        self.assertAlmostEqual(direct_share, 50.0, places=1, msg="1 of 2 won orders was direct")
        self.assertEqual(nbr, 4)
        self.assertEqual(amount_won, 2000)
        self.assertEqual(amount_lost, 1000)

    def test_16_sale_report_columns(self):
        order = self._quote()
        order.action_confirm()
        self.env.flush_all()
        rows = self.env["sale.report"].search_read([("order_reference", "=", f"sale.order,{order.id}")], ["order_path"])
        self.assertTrue(rows)
        self.assertEqual(rows[0]["order_path"], "direct")

    def test_17_salesman_sees_own_analysis(self):
        user = self.env["res.users"].create({
            "name": "Rep", "login": "rep_qt", "email": "rep@example.com",
            "group_ids": [Command.set([self.env.ref("sales_team.group_sale_salesman").id])],
        })
        mine = self._quote()
        mine.user_id = user
        other = self._quote()
        other.user_id = self.env.user
        self.env.flush_all()
        visible = self.env["sale.quote.analysis"].with_user(user).search([("order_id", "in", (mine | other).ids)])
        self.assertEqual(visible.order_id, mine)

    def test_18_form_mark_lost_action(self):
        order = self._quote()
        action = order.action_mark_lost()
        self.assertEqual(action["res_model"], "sale.quote.lost")
        wiz = Form(self.env["sale.quote.lost"].with_context(action["context"]))
        wiz.lost_reason_id = self.reason_price
        wiz.save().action_mark_lost()
        self.assertEqual(order.quote_outcome, "lost")
