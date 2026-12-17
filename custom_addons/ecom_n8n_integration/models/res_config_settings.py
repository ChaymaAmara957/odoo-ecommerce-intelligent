from odoo import fields, models

from .n8n_client import DEFAULT_BASE_URL, DEFAULT_CART_PATH, DEFAULT_CHATBOT_PATH


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    n8n_base_url = fields.Char(
        string='URL du serveur n8n', config_parameter='ecom_n8n_integration.base_url',
        default=DEFAULT_BASE_URL)
    n8n_chatbot_path = fields.Char(
        string='Webhook chatbot', config_parameter='ecom_n8n_integration.chatbot_path',
        default=DEFAULT_CHATBOT_PATH)
    n8n_cart_path = fields.Char(
        string='Webhook paniers abandonnés', config_parameter='ecom_n8n_integration.cart_path',
        default=DEFAULT_CART_PATH)
    n8n_chatbot_enabled = fields.Boolean(
        string='Activer le chatbot IA sur le site', config_parameter='ecom_n8n_integration.chatbot_enabled',
        default=True)
