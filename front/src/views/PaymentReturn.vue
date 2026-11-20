<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  CheckCircle2,
  Clock3,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  TriangleAlert,
} from '@lucide/vue'

import { verifyBillingPayment } from '@/service/api'

const route = useRoute()
const state = ref('loading')
const message = ref('Nous confirmons la transaction directement auprès de Paystack.')

const reference = computed(() => {
  if (typeof route.query.reference === 'string') return route.query.reference
  if (typeof route.query.trxref === 'string') return route.query.trxref
  return ''
})

async function verifyPayment() {
  if (!reference.value) {
    state.value = 'error'
    message.value = 'La référence du paiement est absente de cette adresse.'
    return
  }

  try {
    state.value = 'loading'
    message.value = 'Nous confirmons la transaction directement auprès de Paystack.'
    const payment = await verifyBillingPayment(reference.value)

    if (payment.status !== 'success') {
      state.value = 'pending'
      message.value = 'Le paiement est encore en cours de traitement. Vous pouvez relancer la vérification dans quelques instants.'
      return
    }

    state.value = 'success'
    message.value = 'Votre paiement est confirmé. L\u2019offre Essentiel est maintenant active pour votre organisation.'
  } catch (reason) {
    if (reason.status === 409) {
      state.value = 'pending'
      message.value = 'Paystack n\u2019a pas encore confirmé la transaction. Patientez quelques instants puis réessayez.'
      return
    }

    state.value = 'error'
    message.value = reason.message || 'La vérification du paiement a échoué.'
  }
}

onMounted(verifyPayment)
</script>

<template>
  <section class="payment-return">
    <article class="result-card" aria-live="polite">
      <span class="result-icon" :class="state">
        <LoaderCircle v-if="state === 'loading'" class="spin" />
        <CheckCircle2 v-else-if="state === 'success'" />
        <Clock3 v-else-if="state === 'pending'" />
        <TriangleAlert v-else />
      </span>

      <span class="eyebrow"><ShieldCheck /> Paiement sécurisé</span>
      <h1>
        {{
          state === 'loading'
            ? 'Vérification en cours'
            : state === 'success'
              ? 'Paiement confirmé'
              : state === 'pending'
                ? 'Confirmation en attente'
                : 'Vérification impossible'
        }}
      </h1>
      <p>{{ message }}</p>

      <div v-if="reference" class="reference">
        <span>Référence</span>
        <strong>{{ reference }}</strong>
      </div>

      <div v-if="state !== 'loading'" class="actions">
        <button v-if="state === 'pending' || state === 'error'" type="button" @click="verifyPayment">
          <RefreshCw /> Vérifier à nouveau
        </button>
        <RouterLink to="/abonnement">
          {{ state === 'success' ? 'Voir mon abonnement' : 'Retour à la facturation' }}
        </RouterLink>
      </div>
    </article>
  </section>
</template>

<style scoped>
.payment-return{display:grid;min-height:72vh;place-items:center;padding:34px 16px;color:#172033}.result-card{width:100%;max-width:560px;border:1px solid #e2e8f0;border-radius:24px;background:#fff;padding:42px;text-align:center;box-shadow:0 24px 64px rgba(15,23,42,.09)}.result-icon{display:grid;width:76px;height:76px;margin:0 auto 24px;place-items:center;border-radius:50%;background:#eff6ff;color:#2563eb}.result-icon.success{background:#ecfdf5;color:#059669}.result-icon.pending{background:#fff7ed;color:#ea580c}.result-icon.error{background:#fef2f2;color:#dc2626}.result-icon svg{width:35px;height:35px}.eyebrow{display:inline-flex;align-items:center;gap:7px;color:#2563eb;font-size:11px;font-weight:850;letter-spacing:.1em;text-transform:uppercase}.eyebrow svg{width:15px}.result-card h1{margin:12px 0 11px;font-size:clamp(28px,5vw,38px);line-height:1.1;letter-spacing:-.045em}.result-card>p{max-width:440px;margin:0 auto;color:#64748b;line-height:1.7}.reference{display:grid;gap:5px;margin:25px 0 0;border-radius:13px;background:#f8fafc;padding:14px}.reference span{color:#94a3b8;font-size:11px;font-weight:750;text-transform:uppercase;letter-spacing:.08em}.reference strong{overflow-wrap:anywhere;color:#475569;font-size:12px}.actions{display:flex;flex-wrap:wrap;justify-content:center;gap:11px;margin-top:28px}.actions button,.actions a{display:inline-flex;min-height:46px;align-items:center;justify-content:center;gap:8px;border:0;border-radius:12px;padding:11px 17px;font-size:13px;font-weight:800;text-decoration:none;cursor:pointer}.actions button{background:#eff6ff;color:#1d4ed8}.actions a{background:#2563eb;color:#fff}.actions svg{width:17px}.spin{animation:spin 1s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}@media(max-width:520px){.payment-return{padding-inline:0}.result-card{padding:30px 21px}.actions{display:grid}.actions button,.actions a{width:100%}}
.result-card h1{font-weight:600}.result-card :where(.eyebrow,.reference span,.reference strong,.actions button,.actions a){font-weight:650}
</style>
