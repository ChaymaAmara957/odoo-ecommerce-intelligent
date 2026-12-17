import logging

import requests

from odoo import api, models

_logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = 'http://n8n:5678'
DEFAULT_CHATBOT_PATH = '/webhook/odoo-chatbot'
DEFAULT_CART_PATH = '/webhook/odoo-abandoned-cart'


class N8nClient(models.AbstractModel):
    """Client HTTP commun pour déclencher les webhooks n8n depuis Odoo."""
    _name = 'ecom.n8n.client'
    _description = 'Client webhook n8n'

    @api.model
    def _get_param(self, key, default):
        return self.env['ir.config_parameter'].sudo().get_param('ecom_n8n_integration.%s' % key) or default

    @api.model
    def _get_url(self, flow):
        base = self._get_param('base_url', DEFAULT_BASE_URL).rstrip('/')
        if flow == 'chatbot':
            path = self._get_param('chatbot_path', DEFAULT_CHATBOT_PATH)
        else:
            path = self._get_param('cart_path', DEFAULT_CART_PATH)
        return base + '/' + path.lstrip('/')

    @api.model
    def call_webhook(self, flow, payload, timeout=60):
        """POST JSON vers le webhook n8n ; renvoie le JSON de réponse (dict) ou lève une exception."""
        url = self._get_url(flow)
        _logger.info("Appel du webhook n8n %s (%s)", flow, url)
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        try:
            data = response.json()
        except ValueError:
            data = {'reply': response.text}
        if isinstance(data, list):
            data = data[0] if data else {}
        return data
