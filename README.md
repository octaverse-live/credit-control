# Free Odoo 20 Sales and Credit Apps: Credit Limits, Late Fees and Quote Conversion

Free, open-source Odoo 20 modules by [Octaverse](https://octaverse.live) for Community and Enterprise:
credit limits, credit holds, late-payment interest, card surcharges and quote conversion tracking. Each app comes with a step-by-step guide, a video walkthrough and a free Excel worksheet on the
[Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

| App | Technical name | What it does | Step-by-step guide |
| --- | --- | --- | --- |
| [Octaverse Credit Control](octaverse_credit_control/) | `octaverse_credit_control` | Hard credit limits with approvals, late-payment interest and payment-method surcharges for Odoo 20. | [Credit limits, late fees and card surcharges in Odoo 20](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges) |
| [Octaverse Credit Control: Inventory](octaverse_credit_control_stock/) | `octaverse_credit_control_stock` | Block delivery validation for customers over their credit limit, overdue or on credit hold. | Covered in the Credit Control guide |
| [Octaverse Quote Tracking](octaverse_quote_tracking/) | `octaverse_quote_tracking` | Win rate, lost reasons, days to convert, and quoted versus direct orders for Odoo 20 Sales. | [Quote conversion, win rate and lost reasons in Odoo 20](https://octaverse.live/knowledge-hub/odoo-quote-conversion-win-rate-lost-reasons) |

The apps are independent, except Credit Control: Inventory, which installs by itself when Credit Control and Inventory are both present.

## What each app does

### Odoo Credit Control: Credit Limits, Credit Holds and Late Payment Interest for Odoo 20

Odoo's own credit limit only warns. Credit Control blocks orders, deliveries and invoices for customers over their limit, overdue or on hold, with an approval path for exceptions, and adds late-payment interest and card surcharges.

### Odoo Credit Hold on Deliveries: Block Shipping to Customers Over Their Credit Limit (Odoo 20)

A bridge between Octaverse Credit Control and Inventory. It installs on its own when both are present, and stops goods leaving the warehouse for a customer that Credit Control would block.

### Odoo Quote Conversion Tracking: Win Rate, Lost Reasons and Days to Convert in Odoo 20

Quote-to-order conversion for Odoo 20 Sales: which quotations win, which orders were never quoted, why quotations are lost, and how long they take to convert.

## Installation

1. Clone the `20.0` branch and add the repository folder to your `addons_path`:
   ```bash
   git clone -b 20.0 https://github.com/octaverse-live/sales.git
   ```
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Install the apps you want. Each app's README explains the setup.

## Running the tests

```bash
odoo-bin -d <database> -i <module> --test-tags /<module> --stop-after-init
```

## Other free Odoo 20 apps by Octaverse

- [Purchasing apps for Odoo 20](https://github.com/octaverse-live/purchase): competitive RFQs with bid comparison, and vendor bills recorded before the goods arrive.
- [Security and audit apps for Odoo 20](https://github.com/octaverse-live/security): a tamper-evident audit log and a security auditor with 39 checks.
- [Approvals and payment controls apps for Odoo 20](https://github.com/octaverse-live/approvals): multi-level approval workflows and vendor bank account change control.
- [Shipping and inventory apps for Odoo 20](https://github.com/octaverse-live/shipping): carrier rate shopping, EasyPost, dual units and offcuts, and multi-warehouse sourcing.

## Support

Open an issue in this repository or write to [support@octaverse.live](mailto:support@octaverse.live).

## License

LGPL-3.
