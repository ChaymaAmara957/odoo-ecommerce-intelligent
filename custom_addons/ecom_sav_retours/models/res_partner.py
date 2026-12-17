from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    sav_return_count = fields.Integer(compute='_compute_sav_return_count', string='Retours SAV')

    def _compute_sav_return_count(self):
        data = self.env['sav.return.request']._read_group(
            [('partner_id', 'in', self.ids)], ['partner_id'], ['__count'])
        counts = {partner.id: count for partner, count in data}
        for partner in self:
            partner.sav_return_count = counts.get(partner.id, 0)

    def action_view_sav_returns(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('ecom_sav_retours.action_sav_return_request')
        action['domain'] = [('partner_id', '=', self.id)]
        action['context'] = {'default_partner_id': self.id}
        return action
