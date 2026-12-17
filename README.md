# Plateforme E-Commerce Intelligente — Odoo 19 + n8n + IA

Projet final — Gestion des Technologies de l'Information (ISG Sousse).
Sujet n°1 : **Plateforme E-Commerce Intelligente (boutique en ligne)**.

Boutique en ligne complète basée sur **Odoo 19 Community** (Site Web, eCommerce, Stock, Ventes, Facturation),
enrichie d'un **module personnalisé de gestion des retours / SAV automatisée** et de deux **workflows n8n**
intégrés à Odoo et pilotés par un agent IA (Google Gemini) :

1. **Chatbot IA d'assistance client** intégré au site Odoo : vérifie l'état des stocks et le suivi de commande en
   temps réel dans Odoo, enregistre des demandes de retour SAV et transfère vers un conseiller si besoin.
2. **Relance automatique des paniers abandonnés** : Odoo détecte les paniers abandonnés, n8n les analyse
   (stock, historique client, score) et l'IA rédige un e-mail de relance personnalisé envoyé par Odoo.

## Équipe

| Membre | Rôle |
|---|---|
| Med Yessine Amri | Chef d'équipe — dépôt GitHub, environnement Docker, module d'intégration n8n, revue des Pull Requests |
| Chayma Amara | Module personnalisé `ecom_sav_retours` (retours / SAV) |
| Bayram Alaya | Workflows n8n et agent IA (Gemini) |
| Farah Ben Belgacem | Modules natifs (Site Web, eCommerce, Stock, Ventes, Facturation), portail client, modélisation UML/BPMN |

## Stack technique

| Composant | Image Docker | Port |
|---|---|---|
| Odoo 19 Community | `odoo:19.0` | http://localhost:8069 |
| PostgreSQL 16 | `postgres:16` | interne (5432) |
| n8n | `n8nio/n8n` | http://localhost:5678 |

## Structure du dépôt

```
.
├── docker-compose.yml          # Odoo 19 + PostgreSQL 16 + n8n
├── config/
│   └── odoo.conf               # configuration Odoo commune
├── custom_addons/
│   ├── ecom_sav_retours/       # module personnalisé : retours / SAV automatisé
│   └── ecom_n8n_integration/   # chatbot IA du site + déclencheurs n8n + API appelées par n8n
├── workflows/
│   ├── chatbot_ia_assistance_client.json
│   └── relance_ia_paniers_abandonnes.json
└── docs/                       # diagrammes (Use Case, BPMN), rapport et présentation
```

## Lancer le projet

### 1. Prérequis
- Docker Desktop (avec Docker Compose)
- Git / GitHub Desktop
- Une clé API Google Gemini gratuite : https://aistudio.google.com/apikey

### 2. Démarrer les conteneurs
```bash
git clone https://github.com/ChaymaAmara957/odoo-ecommerce-intelligent.git
cd odoo-ecommerce-intelligent
docker compose up -d
```

### 3. Créer la base Odoo `ecommerce` et installer les modules
```bash
docker compose exec odoo odoo db --db_host db -r odoo -w odoo init ecommerce --with-demo --language fr_FR --country TN
docker compose exec odoo odoo -d ecommerce -i website_sale,sale_management,stock,account,ecom_sav_retours,ecom_n8n_integration --stop-after-init --no-http
docker compose restart odoo
```
Connexion : http://localhost:8069 — identifiant `admin`, mot de passe `admin`.

> Alternative graphique : http://localhost:8069/web/database/manager (mot de passe maître `admin`), créer la base
> `ecommerce`, puis installer depuis *Applications* : Site Web, eCommerce, Inventaire, Ventes, Facturation,
> « E-Commerce - Gestion des retours et SAV » et « E-Commerce - Intégration n8n ».

### 4. Configurer n8n
1. Ouvrir http://localhost:5678 et créer le compte propriétaire.
2. Importer les workflows :
   ```bash
   docker compose exec n8n n8n import:workflow --separate --input=/workflows
   ```
   (ou dans l'interface : *Create workflow* → menu `…` → *Import from File*).
3. Créer l'identifiant **Google Gemini (PaLM) API** (*Credentials* → *Add credential*) avec la clé API Gemini,
   puis le sélectionner dans les nœuds « Gemini (analyse) », « Gemini (réponse) » et « Gemini (rédaction) ».
4. Vérifier le nœud **Config Odoo** de chaque workflow (URL `http://odoo:8069`, base `ecommerce`, `admin` / `admin`).
5. **Publier** (activer) les deux workflows.

### 5. Paramètres côté Odoo
*Ventes → Configuration → Paramètres → Automatisation n8n et IA* :
- URL du serveur n8n : `http://n8n:5678` (nom du service Docker)
- Webhook chatbot : `/webhook/odoo-chatbot`
- Webhook paniers abandonnés : `/webhook/odoo-abandoned-cart`

*Ventes → Configuration → Paramètres → Retours et SAV* : délai de retour (30 jours par défaut).

## Modules personnalisés

### `ecom_sav_retours` — Gestion des retours / SAV automatisée
- Modèles `sav.return.request` (demande) et `sav.return.line` (articles), séquence `RET/AAAA/0001`.
- Cycle de vie : Brouillon → Soumise → Approuvée → Produits reçus → Clôturée (ou Rejetée / Annulée).
- Contrôles automatiques : délai de retour, quantités retournables (livrées − déjà retournées), appartenance de la commande au client.
- Priorité automatique (produit défectueux / endommagé ou montant ≥ 500), activité « à traiter » pour le responsable SAV.
- Réception : création automatique du **bon de retour de stock** à partir de la livraison validée.
- Clôture : création et validation automatique de l'**avoir client** (remboursement).
- E-mails automatiques au client à chaque étape, **bon de retour PDF**, vues kanban / liste / pivot / graphique.
- **Portail client** : `/my/returns` (liste, détail, formulaire de nouvelle demande).
- **API pour n8n** : `api_create_return()` et `api_get_return_status()` (appelées en JSON-RPC par le chatbot).

### `ecom_n8n_integration` — Intégration Odoo ↔ n8n
- Widget **chatbot IA** sur toutes les pages du site (route `/ecom_chatbot/message`, historique `/ecom_chatbot/history`),
  conversations enregistrées dans *Site Web → eCommerce → Assistant IA (n8n)*.
- **Paniers abandonnés** : tâche planifiée horaire + bouton « Relancer via n8n (IA) » sur les devis → webhook n8n.
- Méthodes appelées par n8n : `n8n_send_cart_reminder()`, `n8n_log_cart_analysis()`, `n8n_flag_escalation()`.

## Workflows n8n

### Chatbot IA — assistance client
`Webhook ← Odoo` → contexte + détection des références → authentification JSON-RPC → **Gemini : analyse d'intention (JSON)**
→ **Switch** (stock / suivi de commande / demande de retour / statut de retour / conseiller / général)
→ contrôles (`IF` informations complètes) → appels **JSON-RPC Odoo** (`product.product`, `sale.order`,
`sav.return.request`, `ecom.chatbot.conversation`) → **Agent IA Gemini avec mémoire** → réponse JSON renvoyée à Odoo.

### Relance IA des paniers abandonnés
`Webhook ← Odoo (cron / bouton)` → authentification → boucle sur les paniers → relecture du panier, des lignes,
du stock et de l'historique client (JSON-RPC) → règles métier (segment, score, disponibilité)
→ `IF` tous les articles disponibles :
- oui → **Gemini rédige l'e-mail** → `sale.order.n8n_send_cart_reminder` (Odoo envoie l'e-mail et l'historise) ;
- non → `sale.order.n8n_log_cart_analysis` (note + activité pour le commercial).

## Scénarios de démonstration
- Sur le site, ouvrir la bulle de chat : « Avez-vous le bureau en stock ? », « Où en est ma commande S00012 ? mon e-mail est … »,
  « Je veux retourner la chaise de la commande S00012, elle est abîmée », « Je veux parler à un conseiller ».
- *Portail* : se connecter en client → *Mes retours* → *Demander un retour*.
- *Back-office* : *Retours SAV* → approuver, réceptionner, rembourser (bon de retour stock + avoir).
- Devis / panier en brouillon → bouton **Relancer via n8n (IA)**.

## Dépannage
- `docker compose logs -f odoo` / `docker compose logs -f n8n` pour consulter les journaux.
- Après modification d'un module : `docker compose exec odoo odoo -d ecommerce -u ecom_sav_retours,ecom_n8n_integration --stop-after-init --no-http` puis `docker compose restart odoo`.
- Le chatbot répond « momentanément indisponible » : vérifier que les workflows sont publiés et que la clé Gemini est valide.
