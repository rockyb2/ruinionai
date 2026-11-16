# Mise en place future de la monétisation de RuinionAI

Ce document conserve le plan technique du système retiré du projet. Il sert de guide pour une réimplémentation manuelle, progressive et testable, sans imposer immédiatement un prestataire de paiement.

## État d'avancement

Le domaine complet est maintenant structuré : mesure d'usage, offres,
abonnements, paiements, lots de crédits et journal de transactions. Les quotas
sont intégrés au traitement des réunions et à la limite de membres.

La connexion réseau à Paystack est volontairement laissée à réaliser. Son
contrat est défini dans `agent_résumé/billing/providers/base.py` afin que cette
intégration ne modifie ni les règles de crédits ni les routes de consultation.

## 1. Règles métier à valider avant le code

Définir clairement :

- les offres disponibles et leurs prix en XOF ;
- le nombre de minutes incluses par organisation ;
- la durée de validité des crédits ;
- le nombre maximal de membres par offre ;
- les recharges ponctuelles éventuelles ;
- le comportement en cas de paiement échoué, expiré ou remboursé ;
- la politique de renouvellement et de report des minutes inutilisées.

Le temps doit être stocké en secondes entières. L’interface peut l’afficher en minutes ou en heures, mais la base ne doit pas utiliser de nombres décimaux pour les quotas.

## 2. Modèle de données recommandé

Créer une migration Alembic avec les tables suivantes.

### `subscription_plans`

- `id` : UUID ;
- `code` : identifiant stable et unique de l’offre ;
- `name` ;
- `price_xof` ;
- `included_minutes` ;
- `max_members` ;
- `billing_interval` : `once` ou `monthly` ;
- `is_active` ;
- `created_at`.

### `subscriptions`

- `id` : UUID ;
- `organization_id` ;
- `plan_id` ;
- `status` : `active`, `expired` ou `canceled` ;
- `starts_at` et `ends_at` ;
- `auto_renew` ;
- `created_at`.

Prévoir un index unique partiel pour empêcher plusieurs abonnements actifs sur une même organisation.

### `payments`

- `id` : UUID interne ;
- `organization_id` ;
- `subscription_id`, facultatif ;
- `provider` ;
- `provider_reference`, unique ;
- `amount_xof` et `currency` ;
- `payment_type` : `subscription` ou `topup` ;
- `status` : `pending`, `success`, `failed` ou `refunded` ;
- `paid_at` et `created_at`.

Ne jamais utiliser la référence envoyée par le navigateur comme preuve de paiement. La confirmation doit venir du prestataire via vérification serveur ou webhook signé.

### `credit_grants`

Chaque ligne représente un lot de temps accordé à une organisation : essai, abonnement ou recharge.

- `organization_id` ;
- `subscription_id` et `payment_id`, facultatifs ;
- `source` : `trial`, `subscription` ou `topup` ;
- `total_seconds` ;
- `consumed_seconds` ;
- `reserved_seconds` ;
- `expires_at` et `created_at`.

Ajouter une contrainte garantissant que `consumed_seconds + reserved_seconds <= total_seconds`.

### `credit_transactions`

Journal immuable des mouvements de crédits :

- `credit_grant_id` ;
- `meeting_id` ;
- `operation_id`, unique pour l’idempotence ;
- `type` : `reserve`, `consume` ou `release` ;
- `seconds` ;
- `created_at`.

## 3. Service de crédits

Centraliser toute la logique dans un service métier indépendant des routes HTTP.

Fonctions principales :

- calculer le solde disponible d’une organisation ;
- créer les crédits d’essai à l’inscription ;
- vérifier la limite de membres ;
- réserver des secondes avant un traitement ;
- consommer la réservation après un traitement réussi ;
- libérer la réservation après un échec ou une suppression ;
- activer un abonnement ou une recharge après paiement confirmé.

Les réservations doivent verrouiller les lignes concernées avec `SELECT ... FOR UPDATE` dans une transaction afin d’éviter qu’une organisation lance plusieurs traitements simultanés au-delà de son solde.

Consommer d’abord les lots qui expirent le plus tôt. Les opérations doivent être idempotentes pour supporter les reprises après redémarrage.

## 4. Intégration au traitement des réunions

Ordre recommandé :

1. préparer le fichier audio et déterminer sa durée réelle ;
2. réserver cette durée dans la même logique transactionnelle ;
3. refuser proprement si le solde est insuffisant ;
4. lancer transcription, synthèse et génération du document ;
5. consommer la réservation seulement lorsque le résultat facturable est produit ;
6. libérer la réservation en cas d’échec avant ce point ;
7. lors de la récupération d’un traitement interrompu, réutiliser la réservation existante au lieu d’en créer une seconde.

Définir précisément le moment facturable. Par exemple, si la transcription réussit mais que la génération Word échoue, il faut décider si le temps est consommé ou libéré.

## 5. API de facturation

Routes minimales :

- `GET /billing/plans` : offres publiques actives ;
- `GET /billing/usage` : abonnement, solde, temps réservé et historique utile de l’organisation courante ;
- `GET /billing/payments` : paiements de l’organisation ;
- `POST /billing/payments/initialize` : création serveur d’une tentative de paiement ;
- `POST /billing/payments/{reference}/verify` : vérification serveur ;
- `POST /billing/webhooks/{provider}` : réception des événements signés du prestataire.

Les routes de modification doivent exiger un administrateur de l’organisation. Le webhook doit vérifier sa signature à partir du corps brut, puis traiter chaque événement une seule fois.

## 6. Choix du prestataire en Côte d’Ivoire

Comparer les prestataires au moment de l’implémentation selon :

- prise en charge réelle de Mobile Money en Côte d’Ivoire ;
- cartes locales et internationales ;
- paiements récurrents ou prélèvements autorisés ;
- reversements, délais et frais en XOF ;
- qualité des webhooks et de l’environnement de test ;
- procédure KYC pour l’entreprise ;
- gestion des remboursements et support local.

Isoler le prestataire derrière une interface telle que `PaymentProvider`. Le reste du domaine ne doit connaître ni Paystack ni un autre fournisseur. Cela permettra de changer ou d’ajouter un prestataire sans réécrire la gestion des crédits.

Variables d’environnement typiques :

- `PAYMENT_PROVIDER` ;
- `PAYMENT_SECRET_KEY` ;
- `PAYMENT_PUBLIC_KEY` si nécessaire ;
- `PAYMENT_CALLBACK_URL` ;
- `PAYMENT_WEBHOOK_SECRET` si distinct.

Ne jamais commiter de clé réelle.

## 7. Interface utilisateur

Créer une page « Abonnement et utilisation » affichant :

- l’offre actuelle ;
- le temps disponible, utilisé et réservé ;
- la date d’expiration ;
- les limites de membres ;
- les offres et recharges disponibles ;
- l’historique des paiements ;
- les états de paiement sans faire confiance aux paramètres de retour du navigateur.

Après le retour du prestataire, l’interface demande au backend de vérifier le paiement puis recharge l’usage. Elle ne crédite jamais directement le compte.

## 8. Tests indispensables

Backend :

- création unique des crédits d’essai ;
- calcul du solde avec plusieurs lots et dates d’expiration ;
- réservation concurrente ;
- consommation et libération idempotentes ;
- refus lorsque le solde ou la limite de membres est atteint ;
- paiement confirmé une seule fois malgré plusieurs webhooks ;
- rejet d’une signature invalide ;
- contrôle d’accès entre organisations ;
- migration `upgrade` et `downgrade`.

Frontend :

- affichage des états vide, chargement, erreur et succès ;
- formatage correct des secondes et montants XOF ;
- retour de paiement réussi, en attente ou échoué ;
- aucun bouton de paiement accessible à un membre non administrateur si cette restriction est retenue.

## 9. Déploiement progressif

1. Ajouter les tables et le service de crédits sans bloquer les utilisateurs.
2. Enregistrer les durées en mode observation pour comparer avec les traitements réels.
3. Activer les quotas pour une organisation de test.
4. Intégrer le prestataire dans son environnement sandbox.
5. Tester paiements, webhooks, doublons, reprises et remboursements.
6. Activer progressivement la facturation en production avec journalisation et alertes.
7. Prévoir une procédure manuelle d’ajustement des crédits, auditée et réservée aux administrateurs de plateforme.

## 10. Vérifications avant mise en production

- conditions commerciales et politique de remboursement publiées ;
- secrets conservés hors du dépôt ;
- HTTPS obligatoire ;
- webhooks signés, idempotents et journalisés ;
- sauvegarde de la base et procédure de restauration testées ;
- surveillance des paiements en attente et traitements bloqués ;
- tableau de rapprochement entre paiements confirmés et crédits accordés ;
- tests complets et migration validée sur une copie de la base de production.
