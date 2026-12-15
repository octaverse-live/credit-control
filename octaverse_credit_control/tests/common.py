from datetime import date

from odoo import Command

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class CreditControlCommon(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data["company"]
        cls.env.user.group_ids |= cls.env.ref("sales_team.group_sale_manager")
        cls.company.write({
            "account_use_credit_limit": True,
            "credit_block_sale": True,
            "credit_block_invoice": False,
            "credit_overdue_hold_days": 0,
            "credit_include_draft_invoices": True,
        })
        cls.customer = cls.env["res.partner"].create({
            "name": "Credit Customer Inc.",
            "vat": "12-3456789",  # US EIN: Odoo 20 treats contacts with a tax ID as companies
            "property_payment_term_id": False,
        })
        cls.customer.with_company(cls.company).write({
            "use_partner_credit_limit": True,
            "credit_limit": 10000.0,
        })
        cls.service = cls.env["product.product"].create({
            "name": "Consulting Hour",
            "type": "service",
            "list_price": 1000.0,
            "invoice_policy": "order",
            "taxes_id": [Command.clear()],
        })
        cls.manager = cls._create_new_user(
            login="credit_manager", name="Credit Manager",
            group_ids=[Command.set([
                cls.env.ref("octaverse_credit_control.group_credit_manager").id,
                cls.env.ref("sales_team.group_sale_salesman").id,
            ])])
        cls.salesman = cls._create_new_user(
            login="salesman_cc", name="Salesman",
            group_ids=[Command.set([cls.env.ref("sales_team.group_sale_salesman").id])])

    @classmethod
    def _create_new_user(cls, **vals):
        vals.setdefault("company_id", cls.company.id)
        vals.setdefault("company_ids", [Command.set(cls.company.ids)])
        return cls.env["res.users"].with_context(no_reset_password=True).create(vals)

    @classmethod
    def _invoice(cls, amount, invoice_date=None, due_date=None, post=True, partner=None):
        invoice = cls._create_invoice(
            partner_id=(partner or cls.customer).id,
            invoice_date=invoice_date or date.today(),
            invoice_payment_term_id=False,
            invoice_line_ids=[cls._prepare_invoice_line(price_unit=amount, tax_ids=False)],
            post=False,
        )
        if due_date:
            invoice.invoice_date_due = due_date
        if post:
            invoice.with_context(credit_control_skip=True).action_post()
        return invoice

    @classmethod
    def _order(cls, qty, partner=None):
        return cls.env["sale.order"].create({
            "partner_id": (partner or cls.customer).id,
            "order_line": [Command.create({
                "product_id": cls.service.id,
                "product_uom_qty": qty,
                "tax_ids": [Command.clear()],
            })],
        })
