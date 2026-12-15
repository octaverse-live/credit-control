<p align="center"><img src="static/description/banner.png" alt="Odoo Credit Hold on Deliveries: Block Shipping to Customers Over Their Credit Limit (Odoo 20)" width="100%"></p>

# Odoo Credit Hold on Deliveries: Block Shipping to Customers Over Their Credit Limit (Odoo 20)

A bridge between Octaverse Credit Control and Inventory. It installs on its own when both are present, and stops goods leaving the warehouse for a customer that Credit Control would block.

Octaverse Credit Control: Inventory is a free, open-source module by [Octaverse](https://octaverse.live) for Odoo 20 Community and Enterprise.

> **Step-by-step guide:** [credit control in Odoo 20](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges) covers the delivery block together with credit limits, late fees and surcharges, with a 5:58 video walkthrough.

## Screenshots

<p align="center"><img src="static/description/delivery_blocked.jpg" alt="Odoo 20 Credit Control: Inventory: A delivery blocked by Credit Control" width="100%"><br><em>A delivery blocked by Credit Control</em></p>

## Features

- **Delivery validation blocked** for customers that Credit Control would block: over their credit limit, overdue
  beyond the hold days, or on credit hold, when *Block delivery validation* is on in Credit Control's settings.
- The same dialog and override path as sales orders: request an override, or a Credit Manager approves and continues.
- Only outgoing transfers are checked. Receipts and internal transfers are never blocked.

## Installation

Installs automatically when Octaverse Credit Control and Inventory (with Sales) are both installed. Nothing to set up
beyond the switch in *Accounting › Configuration › Settings › Credit Control*.

## FAQ

### Do I need to install this module myself?

No. It installs automatically when Octaverse Credit Control and Inventory are both installed.

### Which transfers are checked?

Only outgoing transfers (deliveries). Receipts and internal transfers are never blocked.

### Can a blocked delivery still go out?

Yes, if a Credit Manager approves an override, the same way as for a blocked sales order.

## Requirements

- Odoo 20.0, Community or Enterprise (tested on both)
- Depends on: Octaverse Credit Control, Sales and Inventory

## Installation

1. Clone the repository (`git clone -b 20.0 https://github.com/octaverse-live/sales.git`) and add it to your addons path, or install the
   module from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/octaverse_credit_control_stock).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **Octaverse Credit Control: Inventory** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i octaverse_credit_control_stock --test-tags /octaverse_credit_control_stock --stop-after-init
```

3 automated tests, run on Odoo 20 Community and Enterprise.

## More in this repository

- **[Octaverse Credit Control](../octaverse_credit_control/)**: Hard credit limits with approvals, late-payment interest and payment-method surcharges for Odoo 20. Guide: [Credit limits, late fees and card surcharges in Odoo 20](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges).
- **[Octaverse Quote Tracking](../octaverse_quote_tracking/)**: Win rate, lost reasons, days to convert, and quoted versus direct orders for Odoo 20 Sales. Guide: [Quote conversion, win rate and lost reasons in Odoo 20](https://octaverse.live/knowledge-hub/odoo-quote-conversion-win-rate-lost-reasons).

## Other free Odoo 20 apps by Octaverse

- [Purchasing apps for Odoo 20](https://github.com/octaverse-live/purchase): competitive RFQs with bid comparison, and vendor bills recorded before the goods arrive.
- [Security and audit apps for Odoo 20](https://github.com/octaverse-live/security): a tamper-evident audit log and a security auditor with 39 checks.
- [Approvals and payment controls apps for Odoo 20](https://github.com/octaverse-live/approvals): multi-level approval workflows and vendor bank account change control.
- [Shipping and inventory apps for Odoo 20](https://github.com/octaverse-live/shipping): carrier rate shopping, EasyPost, dual units and offcuts, and multi-warehouse sourcing.

## Support

Questions and bug reports: open an issue in this repository or write to
[support@octaverse.live](mailto:support@octaverse.live). More Odoo guides on the [Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

## License

LGPL-3.
