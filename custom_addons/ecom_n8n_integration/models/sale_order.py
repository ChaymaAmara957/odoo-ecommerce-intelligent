import logging

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html2plaintext

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    n8n_reminder_state = fields.Selection([
        ('none', 'Non relancé'),
        ('pending', 'Envoyé à n8n'),
        ('sent', 'E-mail de relance envoyé'),
        ('skipped', 'Relance non pertinente'),
        ('error', 'Erreur'),
    ], string='Relance panier (n8n)', default='none', copy=False, tracking=True)
    n8n_reminder_date = fields.Datetime(string='Date de relance', copy=False, readonly=True)
    n8n_reminder_note = fields.Text(string='Analyse IA du panier', copy=False, readonly=True)

    @api.model
    def _get_carts_to_remind(self, limit=50):
        return self.search([
            ('is_abandoned_cart', '=', True),
            ('n8n_reminder_state', '=', 'none'),
            ('partner_id.email', '!=', False),
        ], limit=limit)

    def _send_carts_to_n8n(self):
        if not self:
            return 0
        payload = {
            'event': 'abandoned_cart',
            'database': self.env.cr.dbname,
            'order_ids': self.ids,
            'orders': [{
                'id': order.id,
                'name': order.name,
                'customer': order.partner_id.name,
                'email': order.partner_id.email,
                'amount_total': order.amount_total,
                'currency': order.currency_id.name,
                'website': order.website_id.name,
            } for order in self],
        }
        try:
            self.env['ecom.n8n.client'].call_webhook('cart', payload, timeout=30)
        except Exception as e:  # noqa: BLE001 - toute erreur réseau est journalisée
            _logger.warning("Echec de l'envoi des paniers à n8n : %s", e)
            self.write({'n8n_reminder_state': 'error', 'n8n_reminder_note': str(e)})
            return 0
        self.write({'n8n_reminder_state': 'pending', 'n8n_reminder_date': fields.Datetime.now()})
        return len(self)

    @api.model
    def _cron_n8n_abandoned_carts(self):
        carts = self._get_carts_to_remind()
        count = carts._send_carts_to_n8n()
        _logger.info("%s panier(s) abandonné(s) transmis à n8n", count)

    def action_n8n_cart_reminder(self):
        orders = self.filtered(lambda o: o.state in ('draft', 'sent') and o.order_line)
        if not orders:
            raise UserError(_("Aucun panier / devis à relancer."))
        if any(not o.partner_id.email for o in orders):
            raise UserError(_("Le client doit avoir une adresse e-mail."))
        orders.write({'n8n_reminder_state': 'none'})
        count = orders._send_carts_to_n8n()
        if not count:
            raise UserError(_("n8n est injoignable. Vérifiez l'URL dans la configuration."))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Relance envoyée à n8n'),
                'message': _("%s panier(s) transmis au workflow de relance IA.", count),
                'type': 'success',
                'sticky': False,
            },
        }

    # ------------------------------------------------------------------
    # API appelée par n8n (JSON-RPC)
    # ------------------------------------------------------------------
    def n8n_send_cart_reminder(self, subject, body_html, analysis=False):
        """Envoie l'e-mail de relance rédigé par l'IA et l'historise sur la commande."""
        self.ensure_one()
        order = self.sudo()
        if order.state not in ('draft', 'sent'):
            order.write({'n8n_reminder_state': 'skipped',
                         'n8n_reminder_note': _("Commande déjà confirmée : relance annulée.")})
            return {'success': False, 'message': 'order already confirmed'}
        cart_url = order.get_base_url() + '/shop/cart'
        body = (body_html or '') + (
            '<p style="margin-top:16px"><a href="%s" style="background:#714B67;color:#fff;'
            'padding:10px 18px;border-radius:4px;text-decoration:none">Finaliser ma commande</a></p>' % cart_url)
        mail = self.env['mail.mail'].sudo().create({
            'subject': subject,
            'body_html': body,
            'email_to': order.partner_id.email_formatted,
            'email_from': order.company_id.email_formatted or order.user_id.email_formatted or self.env.user.email_formatted,
            'model': 'sale.order',
            'res_id': order.id,
            'auto_delete': False,
        })
        mail.send()
        order.message_post(
            body=Markup(_("Relance du panier abandonné envoyée par n8n (IA) : <b>%(subject)s</b><br/>%(text)s")) % {
                'subject': subject, 'text': html2plaintext(body_html or '')[:500]},
            subtype_xmlid='mail.mt_note',
        )
        order.write({
            'n8n_reminder_state': 'sent',
            'n8n_reminder_date': fields.Datetime.now(),
            'n8n_reminder_note': analysis or False,
        })
        return {'success': True, 'mail_id': mail.id}

    def n8n_log_cart_analysis(self, analysis, state='skipped'):
        """Historise une analyse IA sans e-mail (ex. produits en rupture) et crée une activité."""
        self.ensure_one()
        order = self.sudo()
        if state not in ('skipped', 'error', 'sent'):
            state = 'skipped'
        order.write({'n8n_reminder_state': state, 'n8n_reminder_note': analysis})
        order.message_post(body=_("Analyse n8n du panier abandonné : %s", analysis), subtype_xmlid='mail.mt_note')
        responsible = order.user_id or order.website_id.salesperson_id
        if responsible:
            order.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=_('Panier abandonné à traiter manuellement'),
                note=analysis,
                user_id=responsible.id,
            )
        return {'success': True}
