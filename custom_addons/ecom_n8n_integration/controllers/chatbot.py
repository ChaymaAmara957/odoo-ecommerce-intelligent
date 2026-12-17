import logging
import uuid

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

FALLBACK_REPLY = ("Désolé, notre assistant est momentanément indisponible. "
                  "Vous pouvez réessayer dans quelques instants ou nous contacter via la page Contact.")


class EcomChatbotController(http.Controller):

    def _get_conversation(self, create=True):
        Conversation = request.env['ecom.chatbot.conversation'].sudo()
        session_key = request.session.get('ecom_chatbot_session')
        conversation = Conversation.search([('session_key', '=', session_key)], limit=1) if session_key else Conversation
        if not conversation and create:
            session_key = uuid.uuid4().hex
            request.session['ecom_chatbot_session'] = session_key
            user = request.env.user
            partner = user.partner_id if not user._is_public() else False
            conversation = Conversation.create({
                'session_key': session_key,
                'partner_id': partner.id if partner else False,
                'visitor_email': partner.email if partner else False,
                'website_id': request.website.id if getattr(request, 'website', False) else False,
                'name': 'Chat %s' % (partner.name if partner else 'visiteur %s' % session_key[:6]),
            })
        return conversation

    @http.route('/ecom_chatbot/history', type='jsonrpc', auth='public', website=True)
    def chatbot_history(self):
        conversation = self._get_conversation(create=False)
        return {'messages': conversation._get_history(30) if conversation else []}

    @http.route('/ecom_chatbot/message', type='jsonrpc', auth='public', website=True)
    def chatbot_message(self, message):
        message = (message or '').strip()[:2000]
        if not message:
            return {'reply': '', 'error': True}
        conversation = self._get_conversation()
        history = conversation._get_history(10)
        conversation._add_message('user', message)
        user = request.env.user
        is_public = user._is_public()
        payload = {
            'session_id': conversation.session_key,
            'conversation_id': conversation.id,
            'message': message,
            'history': history,
            'customer': {
                'logged_in': not is_public,
                'name': '' if is_public else user.partner_id.name,
                'email': conversation.visitor_email or ('' if is_public else user.partner_id.email or ''),
            },
            'website': request.website.name,
            'database': request.env.cr.dbname,
        }
        try:
            data = request.env['ecom.n8n.client'].sudo().call_webhook('chatbot', payload, timeout=90)
            reply = data.get('reply') or data.get('output') or data.get('text') or FALLBACK_REPLY
            escalate = bool(data.get('escalate'))
        except Exception as e:  # noqa: BLE001
            _logger.warning("Webhook chatbot n8n indisponible : %s", e)
            reply, escalate = FALLBACK_REPLY, False
        conversation._add_message('bot', reply)
        return {'reply': reply, 'escalate': escalate}
