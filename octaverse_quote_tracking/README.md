<p align="center"><img src="static/description/banner.png" alt="Odoo Quote Conversion Tracking: Win Rate, Lost Reasons and Days to Convert in Odoo 20" width="100%"></p>

# Odoo Quote Conversion Tracking: Win Rate, Lost Reasons and Days to Convert in Odoo 20

Quote-to-order conversion for Odoo 20 Sales: which quotations win, which orders were never quoted, why quotations are lost, and how long they take to convert.

Octaverse Quote Tracking is a free, open-source module by [Octaverse](https://octaverse.live) for Odoo 20 Community and Enterprise.

> **Step-by-step guide:** [quote conversion, win rate and lost reasons in Odoo 20](https://octaverse.live/knowledge-hub/odoo-quote-conversion-win-rate-lost-reasons), with screenshots, a 4:09 video walkthrough and a free [Quote Conversion Worksheet (Excel)](https://github.com/octaverse-live/knowledge-hub/raw/refs/heads/main/Quote_Conversion_Worksheet.xlsx).

## Screenshots

<p align="center"><img src="static/description/screenshots/11.jpg" alt="Odoo 20 Quote Tracking: Quote Conversion by salesperson" width="100%"><br><em>Quote Conversion by salesperson</em></p>

<p align="center"><img src="static/description/screenshots/06.jpg" alt="Odoo 20 Quote Tracking: From quotation to order, with days to convert" width="100%"><br><em>From quotation to order, with days to convert</em></p>

<p align="center"><img src="static/description/screenshots/08.jpg" alt="Odoo 20 Quote Tracking: Mark as Lost, with a reason" width="100%"><br><em>Mark as Lost, with a reason</em></p>

<p align="center"><img src="static/description/screenshots/14.jpg" alt="Odoo 20 Quote Tracking: Lost amount by reason" width="100%"><br><em>Lost amount by reason</em></p>

## Features

- **Quote history** on every quotation: created, first sent, times sent, amount when first sent.
- **Order path** on every confirmed order: Quoted (with days to convert and change since quote), Direct Order or
  Online Order. *Quoted Outside Odoo* counts phone or portal quotes as quoted.
- **Mark as Lost** replaces Cancel on quotations (setting) and asks for a reason; reasons can require details or be
  excluded from metrics. Also available as a list action for several quotations.
- **Follow-ups**: a to-do for the salesperson when a sent quotation has had no answer for N days; closed on confirmation.
- **Expiry**: quotations past their expiration date are marked Expired; optional automatic cancellation after N days.
- **Reports**: *Sales › Reporting › Quote Conversion* (win rate, direct-order share, days to convert, won/lost/open
  amounts) and *Lost Quotations* (count and amount per reason). Order Path and Quote Outcome are also added to Sales Analysis.
- **Backfill** of existing orders on install.

Win rate = won ÷ (won + lost + expired), over quotations the customer received. Direct orders and unsent drafts are
left out.

## Configuration

*Sales › Configuration › Settings › Quote Tracking*; lost reasons under *Sales › Configuration › Quote Lost Reasons*.

## In the guide

The guide walks through a real scenario in Odoo 20. Jump to:

- [Three Numbers](https://octaverse.live/knowledge-hub/odoo-quote-conversion-win-rate-lost-reasons#definitions)
- [Setup](https://octaverse.live/knowledge-hub/odoo-quote-conversion-win-rate-lost-reasons#setup)
- [Sending a Quotation](https://octaverse.live/knowledge-hub/odoo-quote-conversion-win-rate-lost-reasons#sending)
- [Follow-ups](https://octaverse.live/knowledge-hub/odoo-quote-conversion-win-rate-lost-reasons#followups)

## FAQ

### How do I see the quotation win rate in Odoo 20?

Sales › Reporting › Quote Conversion shows the win rate, days to convert and won, lost and open amounts, by salesperson, customer or month.

### How is the win rate calculated?

Won ÷ (won + lost + expired), over quotations the customer received. Direct orders and unsent drafts are left out.

### Can salespeople record why a quotation was lost?

Yes. Mark as Lost asks for a reason (and details when the reason requires them), and Lost Quotations reports the count and amount per reason.

## Requirements

- Odoo 20.0, Community or Enterprise (tested on both)
- Depends on: Sales

## Installation

1. Clone the repository (`git clone -b 20.0 https://github.com/octaverse-live/sales.git`) and add it to your addons path, or install the
   module from the [Odoo Apps store](https://apps.odoo.com/apps/modules/20.0/octaverse_quote_tracking).
2. Restart Odoo, turn on developer mode, then *Apps › Update Apps List*.
3. Search for **Octaverse Quote Tracking** and click **Activate**.

## Running the tests

```bash
odoo-bin -d <database> -i octaverse_quote_tracking --test-tags /octaverse_quote_tracking --stop-after-init
```

18 automated tests, run on Odoo 20 Community and Enterprise.

## More in this repository

- **[Octaverse Credit Control](../octaverse_credit_control/)**: Hard credit limits with approvals, late-payment interest and payment-method surcharges for Odoo 20. Guide: [Credit limits, late fees and card surcharges in Odoo 20](https://octaverse.live/knowledge-hub/odoo-credit-control-late-fees-surcharges).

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
