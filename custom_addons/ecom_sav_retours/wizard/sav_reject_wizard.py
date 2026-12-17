from odoo import fields, models


class SavRejectWizard(models.TransientModel):
    _name = 'sav.reject.wizard'
    _description = 'Rejet d\'une demande de retour'

    request_id = fields.Many2one('sav.return.request', required=True)
    reason = fields.Text(string='Motif du rejet', required=True)

    def action_confirm(self):
        self.request_id._do_reject(self.reason)
        return {'type': 'ir.actions.act_window_close'}
