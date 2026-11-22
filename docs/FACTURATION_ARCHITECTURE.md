# Architecture de facturation RuinionAI

## Périmètre

La facturation est séparée en couches :

- `models.py` contient les entités persistées et leurs contraintes ;
- `billing/service.py` contient les règles de crédits et d'abonnement ;
- `billing/providers/jeko.py` dialogue uniquement avec la Partner API Jèko ;
- `billing/routes.py` initialise, vérifie et reçoit les webhooks ;
- `front/src/views/Abonnement.vue` affiche l'offre, l'usage et l'historique ;
- `front/src/views/Checkout.vue` collecte le moyen de paiement et redirige vers Jèko ;
- `front/src/views/PaymentReturn.vue` demande au backend de confirmer le statut.

Le domaine métier ne dépend pas de Jèko. Seule la couche `providers` connaît le
format de l'API externe.

## Flux de paiement Jèko

1. Un owner ou admin choisit l'offre Essentiel et un portefeuille.
2. Le backend crée une référence RuinionAI unique.
3. `JekoProvider` envoie le montant en centimes à
   `POST /partner_api/payment_requests`.
4. Le backend conserve la référence RuinionAI et l'identifiant de demande Jèko.
5. Le navigateur est redirigé uniquement vers une URL HTTPS Jèko autorisée.
6. Au retour, le frontend demande une vérification serveur ; il ne crédite rien.
7. Le webhook `TRANSACTION_COMPLETED` reste la source de vérité principale.
8. `confirm_payment` verrouille le paiement et n'active l'abonnement qu'une fois.

Le webhook vérifie la signature HMAC-SHA256 sur le corps brut, puis contrôle :

- le type et le statut de la transaction ;
- le magasin Jèko ;
- la référence et l'identifiant de demande ;
- le montant en centimes et la devise XOF.

## Configuration

Variables requises dans le `.env` du serveur :

```text
JEKO_API_KEY=
JEKO_API_KEY_ID=
JEKO_STORE_ID=
JEKO_WEBHOOK_SECRET=
FRONTEND_URL=https://app.ruinionai.com
```

Dans le Dashboard Business Jèko, configurer l'URL publique suivante :

```text
https://<domaine-api>/billing/webhooks/jeko
```

Jèko ne fournit pas de sandbox séparée. Les validations doivent donc utiliser
un magasin de test dédié et de petits montants réels. Aucun test automatisé du
projet n'appelle l'API Jèko.

## Données

La table `payments` conserve deux identifiants distincts :

- `provider_reference` : référence RuinionAI envoyée à Jèko ;
- `provider_payment_id` : identifiant de la demande créé par Jèko.

La migration `h83d4f6a0c12_add_provider_payment_id.py` ajoute le second champ.
Elle est exécutée automatiquement par `alembic upgrade head` au démarrage Docker.

## Invariants de sécurité

- Les secrets restent exclusivement côté backend.
- Les montants sont des entiers XOF en base et des centimes vers Jèko.
- Une redirection navigateur n'est jamais une preuve de paiement.
- Un paiement ne peut créditer l'organisation qu'une seule fois.
- Le frontend accepte uniquement `pay.jeko.africa` et `link.jeko.africa`.
- Les anciennes transactions conservent leur fournisseur dans `payments.provider`.

## Mise en production

1. Créer ou vérifier le magasin dans Jèko Business.
2. Activer l'accès API du compte.
3. Générer la clé API et son identifiant.
4. Créer le webhook HTTPS et conserver immédiatement son secret.
5. Ajouter les quatre variables `JEKO_*` au `.env` du VPS.
6. Reconstruire et redémarrer le backend et le frontend.
7. Vérifier la migration Alembic et la santé des conteneurs.
8. Faire un paiement réel de faible montant avec le magasin de test.
9. Contrôler le webhook, l'activation de l'offre et l'idempotence d'un second appel.

## Validation locale

```powershell
cd agent_résumé
python -m unittest tests.test_jeko_provider tests.test_billing -v
python -m alembic heads

cd ..\front
npm.cmd run build
```
