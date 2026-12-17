{
    'name': 'E-Commerce - Gestion des retours et SAV',
    'version': '19.0.1.0.0',
    'summary': "Demandes de retour produits, SAV automatisé, avoirs et retours de stock",
    'description': """
Gestion des retours / SAV automatisée
=====================================
* Demandes de retour liées aux commandes e-commerce (back-office, portail client, chatbot IA)
* Contrôle automatique du délai de retour et des quantités retournables
* Workflow : Brouillon > Soumise > Approuvée > Reçue > Remboursée / Rejetée
* Création automatique du bon de retour de stock et de l'avoir client
* Notifications e-mail au client à chaque étape
* Bon de retour PDF, tableaux de bord (kanban, pivot, graphique)
    """,
    'category': 'Website/eCommerce',
    'author': 'ISG Sousse - Equipe E-Commerce Intelligent',
    'license': 'LGPL-3',
    'depends': ['website_sale', 'sale_stock', 'account', 'portal', 'mail'],
    'data': [
        'security/sav_security.xml',
        'security/ir.model.access.csv',
        'data/sav_sequence.xml',
        'data/sav_mail_templates.xml',
        'wizard/sav_reject_wizard_views.xml',
        'views/sav_return_request_views.xml',
        'views/sale_order_views.xml',
        'views/res_partner_views.xml',
        'views/res_config_settings_views.xml',
        'views/sav_menus.xml',
        'views/portal_templates.xml',
        'report/sav_return_report.xml',
    ],
    'installable': True,
    'application': True,
}
