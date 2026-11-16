# Architecture de facturation RuinionAI

## Périmètre livré

La facturation est divisée en couches indépendantes :

- `models.py` contient les entités persistées et leurs contraintes ;
- `billing/service.py` contient toutes les règles métier et transactions ;
- `billing/schemas.py` définit les contrats HTTP ;
- `billing/routes.py` expose uniquement les lectures sûres ;
- `billing/providers/base.py` définit le contrat de la future passerelle ;
- `meeting_processing.py` réserve, consomme ou libère les crédits ;
- `front/src/views/Abonnement.vue` affiche offre, usage et paiements.

Le domaine métier ne doit jamais importer un SDK Paystack.

## Cycle d'une réunion

1. La préparation mesure la durée audio réelle.
2. `reserve_meeting_credits` verrouille les lots disponibles avec
   `SELECT FOR UPDATE` et réserve la durée exacte.
3. Les reprises réutilisent l'opération `meeting:<id>` : elles ne déduisent pas
   une seconde fois.
4. Lorsque toutes les étapes, y compris le document Word, sont terminées,
   `consume_meeting_credits` transforme la réservation en consommation.
5. Un échec avant l'étape Word ou une suppression libère la réservation.
6. Un relevé `organization_usage_records` conserve la mesure finale.

Une panne pendant la génération Word conserve la réservation afin de permettre
une reprise sans refaire la transcription.

## Offres initiales

| Code | Offre | Prix | Temps | Membres |
|---|---|---:|---:|---:|
| `FREE` | Découverte | 0 FCFA | 40 minutes, une fois | 1 |
| `ESSENTIAL` | Essentiel | 5 000 FCFA/mois | 10 heures | 10 |

La migration attribue Découverte et 2 400 secondes à chaque organisation déjà
existante. Les nouvelles organisations sont provisionnées lors de l'inscription.

La recharge prévue est de 5 heures pour 2 500 FCFA. Elle utilise une ligne
`payments` de type `topup`, puis un nouveau `credit_grants` de 18 000 secondes.

## Connexion Paystack à compléter

Créer `billing/providers/paystack.py` avec une classe respectant
`PaymentProvider` :

- `initialize` appelle l'initialisation de transaction côté serveur ;
- `verify` relit la transaction chez Paystack et vérifie statut, montant et XOF ;
- `verify_webhook` compare la signature du corps brut ;
- aucune clé secrète ne doit être renvoyée au navigateur ou journalisée.

Ajouter ensuite :

1. une factory sélectionnant le fournisseur depuis l'environnement ;
2. `POST /billing/payments/initialize` réservé aux owner/admin ;
3. `POST /billing/payments/{reference}/verify` ;
4. un webhook public signé et idempotent ;
5. un appel à `record_pending_payment` avant redirection ;
6. un appel à `confirm_payment` uniquement après vérification serveur réussie.

Variables recommandées :

```text
PAYMENT_PROVIDER=paystack
PAYMENT_SECRET_KEY=
PAYMENT_CALLBACK_URL=
PAYMENT_WEBHOOK_SECRET=
```

## Invariants de sécurité

- Les montants sont des entiers en XOF et les durées des entiers en secondes.
- Une organisation ne possède qu'un abonnement actif.
- `consumed_seconds + reserved_seconds` ne dépasse jamais `total_seconds`.
- Chaque mouvement est identifié par une opération idempotente.
- Le frontend ne confirme jamais un paiement.
- Le statut `success` n'est écrit qu'après vérification par le fournisseur.
- Les anciennes lignes d'abonnement et de paiement ne sont pas supprimées.

## Commandes de validation

```powershell
cd agent_résumé
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m alembic heads

cd ..\front
npm.cmd test -- --run
npm.cmd run build
```
