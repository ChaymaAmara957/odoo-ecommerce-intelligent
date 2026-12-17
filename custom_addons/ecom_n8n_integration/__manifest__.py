{
    'name': 'E-Commerce - Intégration n8n (Chatbot IA)',
    'version': '19.0.1.0.0',
    'summary': "Chatbot IA d'assistance client intégré au site web, connecté au workflow n8n",
    'description': """
Intégration Odoo <-> n8n
========================
* Widget de chatbot IA intégré à toutes les pages du site web Odoo
  (vérification des stocks, suivi de commande, demande de retour SAV) ;
  les messages sont transmis au workflow n8n "Chatbot IA assistance client".
* Historique des conversations du chatbot dans Odoo, escalade vers un conseiller.
* Méthodes appelées par n8n en JSON-RPC pour réécrire les résultats dans Odoo.
    """,
    'category': 'Website/eCommerce',
    'author': 'ISG Sousse - Equipe E-Commerce Intelligent',
    'license': 'LGPL-3',
    'depends': ['website_sale', 'sale_stock', 'ecom_sav_retours'],
    'data': [
        'security/ir.model.access.csv',
        'data/config_data.xml',
        'views/res_config_settings_views.xml',
        'views/chatbot_conversation_views.xml',
        'views/website_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'ecom_n8n_integration/static/src/css/chatbot.css',
            'ecom_n8n_integration/static/src/js/chatbot.js',
        ],
    },
    'installable': True,
    'application': False,
}
