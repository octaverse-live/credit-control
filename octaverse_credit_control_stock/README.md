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

1. Clone the repository (`git clone -b 20.0 https://github.com/octaverse-live/credit_control.git`) and add it to your addons path, or install the
   module from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/octaverse_credit_control_stock).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **Octaverse Credit Control: Inventory** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i octaverse_credit_control_stock --test-tags /octaverse_credit_control_stock --stop-after-init
```

3 automated tests, run on Odoo 20 Community and Enterprise.



## Support

Questions and bug reports: open an issue in this repository or write to
[support@octaverse.live](mailto:support@octaverse.live). More Odoo guides on the [Octaverse knowledge hub](https://octaverse.live/knowledge-hub/).

## License

LGPL-3.
