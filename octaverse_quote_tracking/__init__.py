from . import models
from . import report
from . import wizard


def _post_init_backfill(env):
    """Fill quote tracking fields for orders that existed before the module was installed.

    A quotation counts as sent if an internal user posted a message on it addressed to the customer
    before it was confirmed; that is how Odoo's Send button records it.
    """
    cr = env.cr
    cr.execute("""
        UPDATE sale_order so SET
            quote_date = so.create_date,
            quote_outcome = CASE so.state WHEN 'sale' THEN 'won' WHEN 'cancel' THEN 'lost' ELSE 'open' END,
            date_confirmed = CASE WHEN so.state = 'sale' THEN so.date_order END
    """)
    cr.execute("""
        WITH first_send AS (
            SELECT m.res_id AS order_id, MIN(m.date) AS sent, COUNT(*) AS n
              FROM mail_message m
              JOIN sale_order so ON so.id = m.res_id
              JOIN mail_message_res_partner_rel rel ON rel.mail_message_id = m.id AND rel.res_partner_id = so.partner_id
             WHERE m.model = 'sale.order' AND m.message_type IN ('comment', 'email_outgoing')
               AND (so.state != 'sale' OR m.date <= so.date_order)
             GROUP BY m.res_id
        )
        UPDATE sale_order so SET quote_sent_date = fs.sent, quote_send_count = fs.n, quote_first_amount = so.amount_untaxed
          FROM first_send fs WHERE fs.order_id = so.id
    """)
    cr.execute("""
        UPDATE sale_order so SET
            order_path = CASE WHEN so.quote_sent_date IS NOT NULL OR so.signed_on IS NOT NULL
                              THEN 'quoted' ELSE 'direct' END
         WHERE so.state = 'sale'
    """)
    cr.execute("""
        UPDATE sale_order so SET days_to_convert = GREATEST(EXTRACT(EPOCH FROM (so.date_order - COALESCE(so.quote_sent_date, so.create_date))) / 86400.0, 0)
         WHERE so.state = 'sale' AND so.order_path = 'quoted'
    """)
    cr.execute("""
        UPDATE sale_order so SET quote_outcome = 'expired'
         WHERE so.state IN ('draft', 'sent') AND so.validity_date < CURRENT_DATE
    """)
    if "website_id" in env["sale.order"]._fields:
        cr.execute("UPDATE sale_order SET order_path = 'online' WHERE state = 'sale' AND website_id IS NOT NULL "
                   "AND quote_sent_date IS NULL AND signed_on IS NULL")
    env["sale.order"].invalidate_model()
