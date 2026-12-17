from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

RETURN_REASONS = [
    ('defective', 'Produit défectueux'),
    ('damaged', 'Produit endommagé à la livraison'),
    ('wrong_item', 'Mauvais article reçu'),
    ('not_as_described', 'Non conforme à la description'),
    ('not_satisfied', 'Ne convient pas / changement d\'avis'),
    ('other', 'Autre'),
]


class SavReturnRequest(models.Model):
    _name = 'sav.return.request'
    _description = 'Demande de retour / SAV'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'portal.mixin']
    _order = 'priority desc, date_request desc, id desc'

    name = fields.Char(
        string='Référence', required=True, copy=False, readonly=True,
        default=lambda self: _('Nouveau'), index=True)
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('submitted', 'Soumise'),
        ('approved', 'Approuvée'),
        ('received', 'Produits reçus'),
        ('done', 'Clôturée'),
        ('rejected', 'Rejetée'),
        ('cancel', 'Annulée'),
    ], string='Statut', default='draft', required=True, tracking=True, copy=False)
    origin = fields.Selection([
        ('backend', 'Back-office'),
        ('portal', 'Portail client'),
        ('chatbot', 'Chatbot IA'),
    ], string='Canal', default='backend', required=True, readonly=True)
    priority = fields.Selection([
        ('0', 'Normale'),
        ('1', 'Haute'),
        ('2', 'Urgente'),
    ], string='Priorité', default='0')
    company_id = fields.Many2one(
        'res.company', string='Société', required=True,
        default=lambda self: self.env.company)
    partner_id = fields.Many2one(
        'res.partner', string='Client', required=True, tracking=True, index=True)
    sale_order_id = fields.Many2one(
        'sale.order', string='Commande', required=True, tracking=True, index=True,
        domain="[('partner_id', 'child_of', partner_id), ('state', '=', 'sale')]")
    currency_id = fields.Many2one(related='sale_order_id.currency_id', store=True)
    order_date = fields.Datetime(related='sale_order_id.date_order', string='Date de commande')
    date_request = fields.Datetime(
        string='Date de la demande', default=fields.Datetime.now, required=True, copy=False)
    date_limit = fields.Date(
        string='Date limite de retour', compute='_compute_date_limit', store=True)
    within_window = fields.Boolean(
        string='Dans le délai', compute='_compute_date_limit', store=True)
    reason = fields.Selection(RETURN_REASONS, string='Motif', required=True, default='defective', tracking=True)
    description = fields.Text(string='Description du problème')
    resolution = fields.Selection([
        ('refund', 'Remboursement (avoir)'),
        ('exchange', 'Échange'),
        ('repair', 'Réparation'),
    ], string='Solution', default='refund', required=True, tracking=True)
    line_ids = fields.One2many('sav.return.line', 'request_id', string='Articles retournés', copy=True)
    amount_total = fields.Monetary(
        string='Montant concerné', compute='_compute_amount_total', store=True, currency_field='currency_id')
    user_id = fields.Many2one(
        'res.users', string='Responsable SAV', tracking=True,
        default=lambda self: self.env.user if not self.env.user.share else False)
    rejection_reason = fields.Text(string='Motif du rejet', readonly=True, copy=False)
    picking_id = fields.Many2one('stock.picking', string='Bon de retour stock', readonly=True, copy=False)
    credit_note_id = fields.Many2one('account.move', string='Avoir', readonly=True, copy=False)
    product_count = fields.Integer(compute='_compute_product_count', string='Nb articles')

    _check_name_unique = models.Constraint(
        'UNIQUE(name, company_id)',
        'La référence de la demande de retour doit être unique.',
    )

    # ------------------------------------------------------------------
    # Compute
    # ------------------------------------------------------------------
    @api.model
    def _get_return_window_days(self):
        return int(self.env['ir.config_parameter'].sudo().get_param(
            'ecom_sav_retours.return_window_days', 30))

    @api.depends('sale_order_id.date_order', 'sale_order_id.effective_date', 'date_request')
    def _compute_date_limit(self):
        days = self._get_return_window_days()
        for request in self:
            order = request.sale_order_id
            start = order.effective_date or order.date_order
            if not start:
                request.date_limit = False
                request.within_window = False
                continue
            limit = (start + timedelta(days=days)).date()
            request.date_limit = limit
            request.within_window = (request.date_request or fields.Datetime.now()).date() <= limit

    @api.depends('line_ids.price_subtotal')
    def _compute_amount_total(self):
        for request in self:
            request.amount_total = sum(request.line_ids.mapped('price_subtotal'))

    @api.depends('line_ids.quantity')
    def _compute_product_count(self):
        for request in self:
            request.product_count = int(sum(request.line_ids.mapped('quantity')))

    def _compute_access_url(self):
        super()._compute_access_url()
        for request in self:
            request.access_url = '/my/returns/%s' % request.id

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('Nouveau')) == _('Nouveau'):
                vals['name'] = self.env['ir.sequence'].next_by_code('sav.return.request') or _('Nouveau')
        requests = super().create(vals_list)
        for request in requests:
            if request.partner_id not in request.message_partner_ids:
                request.message_subscribe(partner_ids=request.partner_id.ids)
        return requests

    @api.onchange('sale_order_id')
    def _onchange_sale_order_id(self):
        if self.sale_order_id:
            self.partner_id = self.sale_order_id.partner_id

    @api.constrains('sale_order_id', 'partner_id')
    def _check_order_partner(self):
        for request in self:
            commercial = request.partner_id.commercial_partner_id
            if request.sale_order_id.partner_id.commercial_partner_id != commercial:
                raise ValidationError(_("La commande %s n'appartient pas au client %s.",
                                        request.sale_order_id.name, request.partner_id.display_name))

    def unlink(self):
        if any(r.state not in ('draft', 'cancel') for r in self):
            raise UserError(_("Seules les demandes en brouillon ou annulées peuvent être supprimées."))
        return super().unlink()

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def _send_template(self, xmlid):
        template = self.env.ref(xmlid, raise_if_not_found=False)
        if not template:
            return
        for request in self:
            if request.partner_id.email:
                request.message_post_with_source(template, subtype_xmlid='mail.mt_comment')

    def action_submit(self):
        for request in self:
            if request.state != 'draft':
                continue
            if not request.line_ids:
                raise UserError(_("Ajoutez au moins un article à retourner."))
            if not request.within_window:
                raise UserError(_(
                    "Le délai de retour (%s jours) est dépassé pour la commande %s (date limite : %s).",
                    self._get_return_window_days(), request.sale_order_id.name, request.date_limit))
            request.line_ids._check_returnable_quantity()
            request.state = 'submitted'
            # Priorité automatique : produit défectueux / endommagé ou montant élevé
            if request.reason in ('defective', 'damaged') or request.amount_total >= 500:
                request.priority = '1'
            if request.user_id:
                request.activity_schedule(
                    'mail.mail_activity_data_todo',
                    summary=_("Traiter la demande de retour %s", request.name),
                    user_id=request.user_id.id,
                    date_deadline=fields.Date.context_today(request) + timedelta(days=2),
                )
        self._send_template('ecom_sav_retours.mail_template_sav_submitted')
        return True

    def action_approve(self):
        for request in self:
            if request.state != 'submitted':
                raise UserError(_("Seules les demandes soumises peuvent être approuvées."))
            request.state = 'approved'
            request.activity_feedback(['mail.mail_activity_data_todo'])
        self._send_template('ecom_sav_retours.mail_template_sav_approved')
        return True

    def action_open_reject_wizard(self):
        self.ensure_one()
        return {
            'name': _('Rejeter la demande'),
            'type': 'ir.actions.act_window',
            'res_model': 'sav.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_request_id': self.id},
        }

    def _do_reject(self, reason):
        for request in self:
            if request.state not in ('submitted', 'approved'):
                raise UserError(_("Cette demande ne peut plus être rejetée."))
            request.write({'state': 'rejected', 'rejection_reason': reason})
            request.activity_unlink(['mail.mail_activity_data_todo'])
        self._send_template('ecom_sav_retours.mail_template_sav_rejected')

    def _get_delivery_picking(self):
        self.ensure_one()
        return self.sale_order_id.picking_ids.filtered(
            lambda p: p.picking_type_code == 'outgoing' and p.state == 'done'
        ).sorted('date_done', reverse=True)[:1]

    def _create_return_picking(self):
        """Crée le bon de retour de stock à partir de la livraison validée."""
        self.ensure_one()
        delivery = self._get_delivery_picking()
        if not delivery:
            return False
        wizard = self.env['stock.return.picking'].with_context(
            active_id=delivery.id, active_ids=delivery.ids, active_model='stock.picking',
        ).create({'picking_id': delivery.id})
        qty_by_product = {}
        for line in self.line_ids:
            qty_by_product[line.product_id.id] = qty_by_product.get(line.product_id.id, 0.0) + line.quantity
        for return_line in wizard.product_return_moves:
            return_line.quantity = qty_by_product.pop(return_line.product_id.id, 0.0)
        return wizard._create_return()

    def action_receive(self):
        for request in self:
            if request.state != 'approved':
                raise UserError(_("La demande doit être approuvée avant la réception des produits."))
            picking = request._create_return_picking()
            vals = {'state': 'received'}
            if picking:
                vals['picking_id'] = picking.id
                request.message_post(body=_("Bon de retour de stock %s créé.", picking._get_html_link()))
            request.write(vals)
        return True

    def _prepare_credit_note_vals(self):
        self.ensure_one()
        invoice = self.sale_order_id.invoice_ids.filtered(
            lambda m: m.move_type == 'out_invoice' and m.state == 'posted')[:1]
        lines = []
        for line in self.line_ids:
            lines.append(fields.Command.create({
                'product_id': line.product_id.id,
                'name': '%s - %s' % (self.name, line.product_id.display_name),
                'quantity': line.quantity,
                'price_unit': line.price_unit,
                'tax_ids': [fields.Command.set(line.sale_line_id.tax_ids.ids)],
                'sale_line_ids': [fields.Command.link(line.sale_line_id.id)],
            }))
        return {
            'move_type': 'out_refund',
            'partner_id': self.sale_order_id.partner_invoice_id.id or self.partner_id.id,
            'invoice_origin': self.sale_order_id.name,
            'ref': _('Retour %s', self.name),
            'reversed_entry_id': invoice.id if invoice else False,
            'currency_id': self.currency_id.id,
            'invoice_line_ids': lines,
        }

    def action_refund(self):
        """Clôture la demande : avoir (remboursement) ou simple clôture (échange / réparation)."""
        for request in self:
            if request.state != 'received':
                raise UserError(_("Les produits doivent être reçus avant de clôturer la demande."))
            vals = {'state': 'done'}
            if request.resolution == 'refund':
                credit_note = self.env['account.move'].create(request._prepare_credit_note_vals())
                credit_note.action_post()
                vals['credit_note_id'] = credit_note.id
                request.message_post(body=_("Avoir %s généré.", credit_note._get_html_link()))
            request.write(vals)
        self._send_template('ecom_sav_retours.mail_template_sav_done')
        return True

    def action_cancel(self):
        if any(r.state in ('done',) for r in self):
            raise UserError(_("Une demande clôturée ne peut pas être annulée."))
        self.write({'state': 'cancel'})
        self.activity_unlink(['mail.mail_activity_data_todo'])
        return True

    def action_reset_draft(self):
        self.filtered(lambda r: r.state in ('cancel', 'rejected')).write(
            {'state': 'draft', 'rejection_reason': False})
        return True

    def action_view_picking(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'res_id': self.picking_id.id,
            'view_mode': 'form',
        }

    def action_view_credit_note(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.credit_note_id.id,
            'view_mode': 'form',
        }

    # ------------------------------------------------------------------
    # API externe (appelée par n8n en JSON-RPC / XML-RPC)
    # ------------------------------------------------------------------
    @api.model
    def _find_order_for_customer(self, order_ref, email):
        order = self.env['sale.order'].sudo().search([
            ('name', '=ilike', (order_ref or '').strip()),
            ('state', '=', 'sale'),
        ], limit=1)
        if not order or (order.partner_id.email or '').strip().lower() != (email or '').strip().lower():
            return False
        return order

    @api.model
    def api_create_return(self, order_ref, email, product_name, quantity=1, reason='other', description=''):
        """Crée et soumet une demande de retour depuis le chatbot IA.

        Retourne un dictionnaire {success, message, reference}.
        """
        order = self._find_order_for_customer(order_ref, email)
        if not order:
            return {'success': False, 'message': "Commande introuvable ou e-mail ne correspondant pas à la commande."}
        product_lines = order.order_line.filtered(lambda l: l.product_id and not l.display_type)
        search = (product_name or '').strip().lower()
        def label(line):
            # Nom du produit + description de la ligne (dans la langue de la commande)
            return ('%s %s' % (line.product_id.display_name, line.name or '')).lower().replace('’', "'")
        search = search.replace('’', "'")
        sale_line = product_lines.filtered(lambda l: search and search in label(l))[:1]
        if not sale_line:
            # Correspondance souple : un mot significatif du nom cité suffit
            words = [w for w in search.replace('-', ' ').replace("'", ' ').split() if len(w) > 3]
            sale_line = product_lines.filtered(lambda l: any(w in label(l) for w in words))[:1]
        if not sale_line:
            return {'success': False, 'message': "Le produit '%s' ne fait pas partie de la commande %s." % (product_name, order.name)}
        if reason not in dict(RETURN_REASONS):
            reason = 'other'
        request = self.sudo().create({
            'partner_id': order.partner_id.id,
            'sale_order_id': order.id,
            'origin': 'chatbot',
            'reason': reason,
            'description': description,
            'line_ids': [fields.Command.create({
                'sale_line_id': sale_line.id,
                'quantity': float(quantity or 1),
            })],
        })
        try:
            request.action_submit()
        except (UserError, ValidationError) as e:
            message = e.args[0] if e.args else str(e)
            request.unlink()
            return {'success': False, 'message': message}
        return {
            'success': True,
            'reference': request.name,
            'message': "Demande de retour %s enregistrée et soumise au service après-vente." % request.name,
        }

    @api.model
    def api_get_return_status(self, reference, email):
        request = self.sudo().search([('name', '=ilike', (reference or '').strip())], limit=1)
        if not request or (request.partner_id.email or '').strip().lower() != (email or '').strip().lower():
            return {'success': False, 'message': "Demande de retour introuvable."}
        return {
            'success': True,
            'reference': request.name,
            'order': request.sale_order_id.name,
            'state': dict(self._fields['state'].selection).get(request.state),
            'resolution': dict(self._fields['resolution'].selection).get(request.resolution),
            'amount': request.amount_total,
        }
