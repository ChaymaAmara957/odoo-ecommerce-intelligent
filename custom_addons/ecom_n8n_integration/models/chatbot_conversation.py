from odoo import _, api, fields, models


class ChatbotConversation(models.Model):
    _name = 'ecom.chatbot.conversation'
    _description = 'Conversation du chatbot IA'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'last_message_date desc, id desc'

    name = fields.Char(string='Conversation', required=True, default=lambda self: _('Nouvelle conversation'))
    session_key = fields.Char(string='Clé de session', required=True, index=True, copy=False)
    partner_id = fields.Many2one('res.partner', string='Client', index=True)
    visitor_email = fields.Char(string='E-mail communiqué')
    website_id = fields.Many2one('website', string='Site web')
    message_line_ids = fields.One2many('ecom.chatbot.message', 'conversation_id', string='Échanges')
    message_line_count = fields.Integer(compute='_compute_message_line_count', string='Nb messages')
    last_message_date = fields.Datetime(string='Dernier message', index=True)
    needs_human = fields.Boolean(string='Escalade conseiller', tracking=True)
    escalation_summary = fields.Text(string="Résumé de l'escalade (IA)")
    state = fields.Selection([
        ('open', 'Ouverte'),
        ('escalated', 'À traiter par un conseiller'),
        ('closed', 'Clôturée'),
    ], default='open', string='Statut', tracking=True)

    @api.depends('message_line_ids')
    def _compute_message_line_count(self):
        for conversation in self:
            conversation.message_line_count = len(conversation.message_line_ids)

    def _add_message(self, author, content):
        self.ensure_one()
        self.env['ecom.chatbot.message'].sudo().create({
            'conversation_id': self.id,
            'author': author,
            'content': content,
        })
        self.sudo().last_message_date = fields.Datetime.now()

    def _get_history(self, limit=20):
        self.ensure_one()
        lines = self.message_line_ids.sorted('id')[-limit:]
        return [{'author': l.author, 'content': l.content} for l in lines]

    def action_close(self):
        self.write({'state': 'closed', 'needs_human': False})

    def action_reopen(self):
        self.write({'state': 'open'})

    # ------------------------------------------------------------------
    # API appelée par n8n (JSON-RPC)
    # ------------------------------------------------------------------
    @api.model
    def n8n_flag_escalation(self, conversation_id, summary, email=False):
        """Marque une conversation comme devant être reprise par un conseiller humain."""
        conversation = self.sudo().browse(int(conversation_id)).exists()
        if not conversation:
            return {'success': False, 'message': 'Conversation introuvable'}
        vals = {'needs_human': True, 'state': 'escalated', 'escalation_summary': summary}
        if email and not conversation.visitor_email:
            vals['visitor_email'] = email
        conversation.write(vals)
        manager_group = self.env.ref('sales_team.group_sale_manager', raise_if_not_found=False)
        user = (manager_group and manager_group.sudo().all_user_ids.filtered(lambda u: not u.share)[:1]) or self.env.ref('base.user_admin', raise_if_not_found=False)
        if user:
            conversation.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=_('Chatbot : client à recontacter'),
                note=summary,
                user_id=user.id,
            )
        conversation.message_post(body=_("Escalade demandée par l'agent IA : %s", summary))
        return {'success': True, 'conversation': conversation.name}


class ChatbotMessage(models.Model):
    _name = 'ecom.chatbot.message'
    _description = 'Message du chatbot IA'
    _order = 'id'

    conversation_id = fields.Many2one('ecom.chatbot.conversation', required=True, ondelete='cascade', index=True)
    author = fields.Selection([('user', 'Client'), ('bot', 'Agent IA')], required=True)
    content = fields.Text(string='Message', required=True)
    create_date = fields.Datetime(string='Date', readonly=True)
