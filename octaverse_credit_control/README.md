<p align="center"><img src="static/description/banner.png" alt="Odoo Credit Control: Credit Limits, Credit Holds and Late Payment Interest for Odoo 20" width="100%"></p>

# Odoo Credit Control: Credit Limits, Credit Holds and Late Payment Interest for Odoo 20

Odoo's own credit limit only warns. Credit Control blocks orders, deliveries and invoices for customers over their limit, overdue or on hold, with an approval path for exceptions, and adds late-payment interest and card surcharges.

Octaverse Credit Control is a free, open-source module by [Octaverse](https://octaverse.live) for Odoo 20 Community and Enterprise.

> **Step-by-step guide:** [credit limits, late fees and card surcharges in Odoo 20](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges), with screenshots, a 5:58 video walkthrough and a free [Credit Policy Worksheet (Excel)](https://github.com/octaverse-live/knowledge-hub/raw/refs/heads/main/Credit_Policy_Worksheet.xlsx).

## Screenshots

<p align="center"><img src="static/description/screenshots/04.jpg" alt="Odoo 20 Credit Control: A sales order blocked: the limit, the exposure and the order total" width="100%"><br><em>A sales order blocked: the limit, the exposure and the order total</em></p>

<p align="center"><img src="static/description/screenshots/05.jpg" alt="Odoo 20 Credit Control: Request an override; a credit manager approves and continues" width="100%"><br><em>Request an override; a credit manager approves and continues</em></p>

<p align="center"><img src="static/description/screenshots/08.jpg" alt="Odoo 20 Credit Control: Credit Review: every customer's limit, exposure and status" width="100%"><br><em>Credit Review: every customer's limit, exposure and status</em></p>

<p align="center"><img src="static/description/screenshots/09.jpg" alt="Odoo 20 Credit Control: Late-payment interest, previewed before it's charged" width="100%"><br><em>Late-payment interest, previewed before it's charged</em></p>

## Features

- **Hard limits.** Block order confirmation, delivery validation and invoice posting for customers over their credit
  limit, overdue beyond a number of days, or on credit hold. Each switch is separate.
- **Exposure** = open receivables + confirmed orders not yet invoiced + draft invoices not from orders, in company
  currency. A near-limit threshold warns before the block.
- **Overrides.** A block opens a dialog with the figures. Users request an override; Credit Managers approve and
  continue. Overrides are single-use for one document, or reusable for a customer until a date.
- **Credit categories** (New, Trusted, Key Account...): a default limit, their own blocking policy and interest policy.
- **Credit Review** (*Accounting › Customers › Credit Control*): refreshed daily and on demand, with an optional email
  digest to Credit Managers.
- **Late-payment interest.** Simple daily interest on the outstanding balance after grace days, partial payments
  respected, a fee once per invoice, a cap and a minimum, and an optional legal maximum annual rate. Monthly by
  scheduled action, or manually with a preview. Periods are never charged twice. Credit Managers can waive.
- **Payment-method surcharges.** A surcharge line on quotations and invoices from the expected payment method, with a
  maximum percentage (3% by default) and refund handling. Register Payment offers to invoice a missing surcharge.

Installing changes nothing by itself: Odoo keeps its native warning-only credit limits until you turn blocking on.

## Configuration

*Accounting › Configuration › Settings*:

- **Customer Invoices › Sales Credit Limit** (Odoo's own): master switch and company default limit.
- **Credit Control › Credit Blocking**: what to block, overdue hold days, near-limit threshold, prepaid orders, draft
  invoices in exposure.
- **Credit Categories**, **Late-Payment Interest** and **Surcharges** (rules per payment method).

Give approvers the **Credit Manager** group (Accounting administrators have it).

## Notes

- Odoo 20 treats a contact as a company only if it has a tax ID, so "Skip individuals" (interest) and "Companies
  only" (surcharges) are off by default.
- Deliveries are blocked by the companion module `octaverse_credit_control_stock`, which installs on its own with
  Inventory.

## In the guide

The guide walks through a real scenario in Odoo 20. Jump to:

- [Setup: Switch Blocking On](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges#setup)
- [Credit Categories](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges#categories)
- [What Counts Against the Limit](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges#exposure)
- [When an Order Is Blocked](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges#blocked)

## FAQ

### Does Odoo 20 block sales orders over a customer's credit limit?

Not on its own: Odoo's credit limit only shows a warning. This module blocks order confirmation, delivery validation and invoice posting, with an override that a Credit Manager approves.

### How is a customer's credit exposure calculated?

Open receivables, plus confirmed orders not yet invoiced, plus draft invoices that didn't come from an order, in company currency.

### Can Odoo charge interest on overdue invoices?

Yes, with this module: simple daily interest after a grace period, with a fee, a cap and a minimum, previewed before it's charged and never charged twice for the same period.

## Requirements

- Odoo 20.0, Community or Enterprise (tested on both)
- Depends on: Invoicing, Sales

## Installation

1. Clone the repository (`git clone -b 20.0 https://github.com/octaverse-live/sales.git`) and add it to your addons path, or install the
   module from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/octaverse_credit_control).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **Octaverse Credit Control** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i octaverse_credit_control --test-tags /octaverse_credit_control --stop-after-init
```

28 automated tests, run on Odoo 20 Community and Enterprise.

## More in this repository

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
