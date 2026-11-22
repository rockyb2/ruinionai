<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Check, CreditCard, LoaderCircle, LockKeyhole, ShieldCheck } from '@lucide/vue'
import {
  getBillingPlans,
  getPaymentProviderStatus,
  initializeBillingPayment,
} from '@/service/api'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const error = ref('')
const plans = ref([])
const provider = ref(null)
const paying = ref(false)
const paymentError = ref('')
const paymentMethod = ref('wave')
const paymentMethods = [
  { value: 'wave', label: 'Wave' },
  { value: 'orange', label: 'Orange Money' },
  { value: 'mtn', label: 'MTN Money' },
  { value: 'moov', label: 'Moov Money' },
  { value: 'djamo', label: 'Djamo' },
]

const planCode = computed(() => route.query.plan === 'ESSENTIAL' ? 'ESSENTIAL' : 'FREE')
const plan = computed(() => plans.value.find((item) => item.code === planCode.value))

async function startPayment() {
  if (!provider.value?.configured) {
    paymentError.value = 'Jèko n\u2019est pas encore disponible.'
    return
  }

  if (!plan.value || plan.value.code !== 'ESSENTIAL') {
    paymentError.value = "Cette offre ne peut pas être payée."
    return
  }

  try {
    paying.value = true
    paymentError.value = ''

    const session = await initializeBillingPayment(plan.value.code, paymentMethod.value)

    const authorizationUrl = new URL(session.authorization_url)

    if (
      authorizationUrl.protocol !== 'https:' ||
      !['pay.jeko.africa', 'link.jeko.africa'].includes(authorizationUrl.hostname)
    ) {
      throw new Error("L'adresse de paiement est invalide.")
    }

    window.location.assign(authorizationUrl.toString())
  } catch (reason) {
    paymentError.value =
      reason.message || "Impossible d'ouvrir le paiement Jèko."
    paying.value = false
  }
}

function money(value = 0) {
  return `${new Intl.NumberFormat('fr-FR').format(value)} FCFA`
}

onMounted(async () => {
  try {
    const [planData, providerData] = await Promise.all([
      getBillingPlans(),
      getPaymentProviderStatus(),
    ])
    plans.value = planData
    provider.value = providerData
  } catch (reason) {
    error.value = reason.message || 'Impossible de préparer la commande.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section class="checkout-page">
    <button class="back" type="button" @click="router.push({ name: 'abonnement', query: { plan: planCode } })">
      <ArrowLeft /> Revenir aux offres
    </button>

    <header>
      <span class="eyebrow"><ShieldCheck /> Paiement sécurisé</span>
      <h1>Finaliser votre abonnement</h1>
      <p>Vérifiez votre offre et choisissez votre moyen de paiement.</p>
    </header>

    <div v-if="loading" class="state"><LoaderCircle class="spin" /> Préparation de la commande…</div>
    <div v-else-if="error || !plan" class="state error" role="alert">{{ error || 'Cette offre est introuvable.' }}</div>

    <div v-else class="checkout-grid">
      <article class="order-card">
        <div class="order-title">
          <div><span>Offre sélectionnée</span><h2>{{ plan.name }}</h2></div>
          <strong>{{ money(plan.price_xof) }}<small>/ mois</small></strong>
        </div>

        <ul>
          <li><Check /> {{ plan.included_minutes }} minutes de transcription par mois</li>
          <li><Check /> Jusqu’à {{ plan.max_members }} membres dans l’organisation</li>
          <li><Check /> Quota partagé et historique des consommations</li>
          <li><Check /> Comptes rendus Word et suivi des actions</li>
        </ul>

        <div class="total"><span>Total aujourd’hui</span><strong>{{ money(plan.price_xof) }}</strong></div>
      </article>

      <aside class="payment-card">
        <span class="payment-icon"><CreditCard /></span>
        <h2>Paiement avec Jèko</h2>
        <p>Choisissez votre portefeuille, puis poursuivez sur la page sécurisée Jèko.</p>

        <fieldset class="payment-methods">
          <legend>Moyen de paiement</legend>
          <label
            v-for="method in paymentMethods"
            :key="method.value"
            :class="{ selected: paymentMethod === method.value }"
          >
            <input v-model="paymentMethod" type="radio" name="payment-method" :value="method.value" />
            <span>{{ method.label }}</span>
            <Check v-if="paymentMethod === method.value" />
          </label>
        </fieldset>

        <button
          type="button"
          :disabled="!provider?.configured || paying"
          @click="startPayment"
        >
          <LoaderCircle v-if="paying" class="spin" />
          <LockKeyhole v-else />
          {{ paying ? 'Ouverture de Jèko…' : `Payer ${money(plan.price_xof)}` }}
        </button>

        <p v-if="paymentError" class="payment-error" role="alert">
          {{ paymentError }}
        </p>

        <div class="notice" :class="{ ready: provider?.configured }">
          <ShieldCheck />
          <span>{{ provider?.configured ? 'Jèko est prêt à recevoir le paiement.' : 'La passerelle Jèko doit être configurée.' }}</span>
        </div>
        <small>L’abonnement sera activé uniquement après la confirmation sécurisée de Jèko.</small>
      </aside>
    </div>
  </section>
</template>

<style scoped>
.checkout-page{max-width:1100px;margin:0 auto;padding:18px 8px 52px;color:#172033}.back{display:inline-flex;align-items:center;gap:8px;border:0;background:transparent;color:#475569;font-weight:750;padding:6px 0;cursor:pointer}.back svg{width:18px}.checkout-page header{margin:32px 0}.eyebrow{display:inline-flex;align-items:center;gap:7px;color:#2563eb;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase}.eyebrow svg{width:16px}.checkout-page h1{margin:9px 0 8px;font-size:clamp(30px,4vw,44px);line-height:1.08;letter-spacing:-.045em}.checkout-page header p,.payment-card p{margin:0;color:#64748b;line-height:1.65}.state,.order-card,.payment-card{border:1px solid #e2e8f0;border-radius:20px;background:#fff;padding:28px;box-shadow:0 10px 34px rgba(15,23,42,.055)}.state{display:flex;min-height:180px;align-items:center;justify-content:center;gap:10px}.state svg{width:20px}.error{color:#b91c1c;background:#fff7f7}.spin{animation:spin 1s linear infinite}.checkout-grid{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(320px,.8fr);gap:22px;align-items:start}.order-title{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;padding-bottom:25px;border-bottom:1px solid #e2e8f0}.order-title span{color:#64748b;font-size:12px;font-weight:750;text-transform:uppercase;letter-spacing:.06em}.order-title h2{margin:7px 0 0;font-size:26px}.order-title>strong{font-size:25px;color:#0f172a;white-space:nowrap}.order-title small{font-size:12px;color:#64748b}.order-card ul{display:grid;gap:15px;margin:26px 0;padding:0;list-style:none;color:#475569;font-size:14px}.order-card li{display:flex;gap:10px;align-items:center}.order-card li svg{width:18px;color:#059669;flex:none}.total{display:flex;align-items:center;justify-content:space-between;border-radius:14px;background:#f8fafc;padding:18px}.total span{font-weight:750;color:#475569}.total strong{font-size:22px}.payment-card{position:sticky;top:24px}.payment-icon{display:grid;width:48px;height:48px;place-items:center;border-radius:14px;background:#eff6ff;color:#2563eb}.payment-icon svg{width:23px}.payment-card h2{margin:20px 0 9px;font-size:21px}.payment-card button{display:flex;width:100%;align-items:center;justify-content:center;gap:9px;margin:25px 0 16px;border:0;border-radius:12px;background:#dbe3ef;color:#7b8798;padding:14px 16px;font-weight:800;cursor:not-allowed}.payment-card button svg{width:18px}.notice{display:flex;align-items:flex-start;gap:9px;border:1px solid #bfdbfe;border-radius:12px;background:#eff6ff;padding:13px;color:#1e40af;font-size:12px;font-weight:700;line-height:1.5}.notice.ready{border-color:#bbf7d0;background:#f0fdf4;color:#166534}.notice svg{width:17px;flex:none}.payment-card>small{display:block;margin-top:15px;color:#94a3b8;line-height:1.55}@keyframes spin{to{transform:rotate(360deg)}}@media(max-width:800px){.checkout-grid{grid-template-columns:1fr}.payment-card{position:static}}@media(max-width:520px){.checkout-page{padding-inline:0}.order-title{flex-direction:column}.state,.order-card,.payment-card{padding:22px}}
.payment-card button:not(:disabled){background:#2563eb;color:#fff;cursor:pointer;box-shadow:0 12px 25px rgba(37,99,235,.22)}.payment-card button:not(:disabled):hover{background:#1d4ed8}.payment-error{margin:0 0 16px!important;border:1px solid #fecaca;border-radius:12px;background:#fef2f2;padding:12px;color:#b91c1c!important;font-size:13px;font-weight:700;line-height:1.5}
.checkout-page :where(h1,h2){font-weight:600}.checkout-page :where(.back,.eyebrow,.order-title span,.order-title>strong,.total span,.total strong,.payment-card button,.notice,.payment-error){font-weight:650}
.payment-methods{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin:22px 0 4px;padding:0;border:0}.payment-methods legend{grid-column:1/-1;margin-bottom:2px;color:#334155;font-size:13px;font-weight:650}.payment-methods label{display:flex;min-height:45px;align-items:center;gap:8px;border:1px solid #dbe3ef;border-radius:11px;padding:10px 12px;color:#475569;font-size:13px;cursor:pointer;transition:border-color .18s,background .18s,color .18s}.payment-methods label.selected{border-color:#7aa2ff;background:#eff6ff;color:#1d4ed8}.payment-methods input{position:absolute;opacity:0;pointer-events:none}.payment-methods svg{width:16px;margin-left:auto}.payment-methods label:last-child{grid-column:1/-1}
@media(max-width:420px){.payment-methods{grid-template-columns:1fr}.payment-methods label:last-child{grid-column:auto}}
</style>
