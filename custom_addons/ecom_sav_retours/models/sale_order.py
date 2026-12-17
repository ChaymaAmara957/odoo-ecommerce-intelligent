from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    sav_return_ids = fields.One2many('sav.return.request', 'sale_order_id', string='Demandes de retour')
    sav_return_count = fields.Integer(compute='_compute_sav_return_count', string='Retours')

    def _compute_sav_return_count(self):
        for order in self:
            order.sav_return_count = len(order.sav_return_ids)

    def action_view_sav_returns(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('ecom_sav_retours.action_sav_return_request')
        action['domain'] = [('sale_order_id', '=', self.id)]
        action['context'] = {
            'default_sale_order_id': self.id,
            'default_partner_id': self.partner_id.id,
        }
        return action
