from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    sav_return_window_days = fields.Integer(
        string='Délai de retour (jours)',
        config_parameter='ecom_sav_retours.return_window_days',
        default=30)
