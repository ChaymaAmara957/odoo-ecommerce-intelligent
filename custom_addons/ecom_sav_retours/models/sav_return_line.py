from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class SavReturnLine(models.Model):
    _name = 'sav.return.line'
    _description = 'Article de la demande de retour'

    request_id = fields.Many2one('sav.return.request', string='Demande', required=True, ondelete='cascade', index=True)
    sale_order_id = fields.Many2one(related='request_id.sale_order_id')
    sale_line_id = fields.Many2one(
        'sale.order.line', string='Ligne de commande', required=True,
        domain="[('order_id', '=', sale_order_id), ('display_type', '=', False), ('product_id', '!=', False)]")
    product_id = fields.Many2one(related='sale_line_id.product_id', store=True, string='Produit')
    currency_id = fields.Many2one(related='request_id.currency_id')
    qty_ordered = fields.Float(related='sale_line_id.product_uom_qty', string='Qté commandée')
    qty_delivered = fields.Float(related='sale_line_id.qty_delivered', string='Qté livrée')
    qty_returnable = fields.Float(string='Qté retournable', compute='_compute_qty_returnable')
    quantity = fields.Float(string='Qté à retourner', required=True, default=1.0)
    price_unit = fields.Float(related='sale_line_id.price_unit', string='Prix unitaire')
    price_subtotal = fields.Monetary(
        string='Sous-total', compute='_compute_price_subtotal', store=True, currency_field='currency_id')
    condition = fields.Selection([
        ('new', 'Neuf / non ouvert'),
        ('used', 'Utilisé'),
        ('broken', 'Cassé / défectueux'),
    ], string='État du produit', default='new')

    _check_quantity_positive = models.Constraint(
        'CHECK(quantity > 0)',
        'La quantité retournée doit être strictement positive.',
    )

    @api.depends('quantity', 'sale_line_id.price_unit', 'sale_line_id.discount')
    def _compute_price_subtotal(self):
        for line in self:
            discount = line.sale_line_id.discount or 0.0
            line.price_subtotal = line.quantity * line.sale_line_id.price_unit * (1 - discount / 100.0)

    @api.depends('sale_line_id', 'request_id.state')
    def _compute_qty_returnable(self):
        for line in self:
            if not line.sale_line_id:
                line.qty_returnable = 0.0
                continue
            # Quantité de référence : livrée si disponible, sinon commandée (produits services / non stockés)
            base_qty = line.sale_line_id.qty_delivered or line.sale_line_id.product_uom_qty
            other_lines = self.search([
                ('sale_line_id', '=', line.sale_line_id.id),
                ('request_id.state', 'not in', ('draft', 'rejected', 'cancel')),
                ('id', '!=', line._origin.id or 0),
            ])
            line.qty_returnable = max(base_qty - sum(other_lines.mapped('quantity')), 0.0)

    def _check_returnable_quantity(self):
        for line in self:
            if line.quantity > line.qty_returnable:
                raise ValidationError(_(
                    "Quantité à retourner trop élevée pour %(product)s : %(qty)s demandée(s), %(max)s retournable(s).",
                    product=line.product_id.display_name, qty=line.quantity, max=line.qty_returnable))
