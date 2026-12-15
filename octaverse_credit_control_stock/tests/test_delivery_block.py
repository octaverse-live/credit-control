from odoo import Command
from odoo.tests import tagged

from odoo.addons.octaverse_credit_control.models.exceptions import CreditControlBlocked
from odoo.addons.octaverse_credit_control.tests.common import CreditControlCommon


@tagged("post_install", "-at_install")
class TestDeliveryBlock(CreditControlCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.group_ids |= cls.env.ref("stock.group_stock_manager")
        cls.company.credit_block_delivery = True
        cls.goods = cls.env["product.product"].create({
            "name": "Widget",
            "type": "consu",
            "is_storable": True,
            "list_price": 1000.0,
            "invoice_policy": "delivery",
            "taxes_id": [Command.clear()],
        })

    def _confirmed_delivery(self):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [Command.create({"product_id": self.goods.id, "product_uom_qty": 2,
                                           "tax_ids": [Command.clear()]})],
        })
        order.action_confirm()
        picking = order.picking_ids
        picking.move_ids.quantity = 2
        return picking

    def test_01_hold_blocks_delivery(self):
        picking = self._confirmed_delivery()
        self.customer.with_company(self.company).with_user(self.manager).write(
            {"credit_hold": True, "credit_hold_reason": "Disputed payments"})
        with self.assertRaises(CreditControlBlocked):
            picking.button_validate()
        action = picking.with_context(credit_control_interactive=True).button_validate()
        self.assertEqual(action["res_model"], "account.credit.block.wizard")
        self.assertNotEqual(picking.state, "done")

    def test_02_over_limit_after_order_blocks_delivery(self):
        picking = self._confirmed_delivery()  # 2,000 to invoice
        self._invoice(9000.0)  # now 11,000 exposure
        with self.assertRaises(CreditControlBlocked):
            picking.button_validate()

    def test_03_within_limit_delivers(self):
        picking = self._confirmed_delivery()
        picking.button_validate()
        self.assertEqual(picking.state, "done")
