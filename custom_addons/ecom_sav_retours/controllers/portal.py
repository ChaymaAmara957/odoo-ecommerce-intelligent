from odoo import _, fields, http
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request

from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager

from ..models.sav_return_request import RETURN_REASONS


class SavReturnPortal(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'sav_return_count' in counters:
            Return = request.env['sav.return.request']
            values['sav_return_count'] = Return.search_count(self._sav_domain()) \
                if Return.has_access('read') else 0
        return values

    def _sav_domain(self):
        partner = request.env.user.partner_id
        return [('partner_id', 'child_of', [partner.commercial_partner_id.id])]

    def _sav_returnable_orders(self):
        partner = request.env.user.partner_id
        return request.env['sale.order'].sudo().search([
            ('partner_id', 'child_of', [partner.commercial_partner_id.id]),
            ('state', '=', 'sale'),
        ], order='date_order desc')

    @http.route(['/my/returns', '/my/returns/page/<int:page>'], type='http', auth='user', website=True)
    def portal_my_returns(self, page=1, **kw):
        Return = request.env['sav.return.request']
        domain = self._sav_domain()
        count = Return.search_count(domain)
        pager = portal_pager(url='/my/returns', total=count, page=page, step=self._items_per_page)
        returns = Return.search(domain, order='date_request desc', limit=self._items_per_page, offset=pager['offset'])
        values = self._prepare_portal_layout_values()
        values.update({
            'returns': returns,
            'page_name': 'sav_returns',
            'pager': pager,
            'default_url': '/my/returns',
        })
        return request.render('ecom_sav_retours.portal_my_returns', values)

    @http.route(['/my/returns/<int:return_id>'], type='http', auth='user', website=True)
    def portal_my_return_detail(self, return_id, **kw):
        try:
            return_sudo = self._document_check_access('sav.return.request', return_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        values = self._prepare_portal_layout_values()
        values.update({
            'return_request': return_sudo,
            'page_name': 'sav_return',
        })
        return request.render('ecom_sav_retours.portal_my_return_detail', values)

    @http.route(['/my/returns/new'], type='http', auth='user', website=True, methods=['GET', 'POST'])
    def portal_new_return(self, order_id=None, **post):
        orders = self._sav_returnable_orders()
        order = orders.filtered(lambda o: str(o.id) == str(order_id))[:1] if order_id else False
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'sav_return_new',
            'orders': orders,
            'order': order,
            'reasons': RETURN_REASONS,
            'error': False,
        })
        if request.httprequest.method == 'POST' and order:
            lines = []
            for sale_line in order.order_line.filtered(lambda l: l.product_id and not l.display_type):
                qty = float(post.get('qty_%s' % sale_line.id) or 0)
                if qty > 0:
                    lines.append(fields.Command.create({'sale_line_id': sale_line.id, 'quantity': qty}))
            if not lines:
                values['error'] = _("Indiquez la quantité d'au moins un article à retourner.")
                return request.render('ecom_sav_retours.portal_new_return', values)
            reason = post.get('reason') if post.get('reason') in dict(RETURN_REASONS) else 'other'
            return_sudo = request.env['sav.return.request'].sudo().create({
                'partner_id': order.partner_id.id,
                'sale_order_id': order.id,
                'origin': 'portal',
                'reason': reason,
                'resolution': post.get('resolution') if post.get('resolution') in ('refund', 'exchange', 'repair') else 'refund',
                'description': post.get('description'),
                'line_ids': lines,
            })
            try:
                return_sudo.action_submit()
            except (UserError, ValidationError) as e:
                return_sudo.unlink()
                values['error'] = e.args[0] if e.args else str(e)
                return request.render('ecom_sav_retours.portal_new_return', values)
            return request.redirect('/my/returns/%s?message=created' % return_sudo.id)
        return request.render('ecom_sav_retours.portal_new_return', values)
