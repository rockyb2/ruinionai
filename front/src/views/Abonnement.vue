<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Check, Clock3, CreditCard, LoaderCircle, ShieldCheck, Sparkles } from '@lucide/vue'
import { getBillingPlans, getBillingUsage, getPaymentProviderStatus, listBillingPayments } from '@/service/api'

defineProps({
  embedded: { type: Boolean, default: false },
})

const loading = ref(true)
const error = ref('')
const usage = ref(null)
const plans = ref([])
const payments = ref([])
const provider = ref(null)
const route = useRoute()
const router = useRouter()
const requestedPlan = computed(() => route.query.plan === 'ESSENTIAL' ? 'ESSENTIAL' : null)

const percentage = computed(() => Math.min(usage.value?.usage_percent || 0, 100))

function duration(seconds = 0) {
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  if (hours) return `${hours} h ${minutes.toString().padStart(2, '0')} min`
  return `${minutes} min`
}

function money(value) {
  return new Intl.NumberFormat('fr-FR').format(value) + ' FCFA'
}

function date(value) {
  return value ? new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium' }).format(new Date(value)) : 'Sans expiration'
}

function choosePlan(plan) {
  if (usage.value?.plan.code === plan.code) return
  router.push({ name: 'paiement', query: { plan: plan.code } })
}

onMounted(async () => {
  try {
    const [usageData, planData, paymentData, providerData] = await Promise.all([
      getBillingUsage(), getBillingPlans(), listBillingPayments(), getPaymentProviderStatus(),
    ])
    usage.value = usageData
    plans.value = planData
    payments.value = paymentData
    provider.value = providerData
  } catch (reason) {
    error.value = reason.message || 'Impossible de charger la facturation.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section class="billing-page" :class="{ embedded }">
    <header class="page-intro">
      <div>
        <span class="eyebrow"><ShieldCheck /> Facturation sécurisée</span>
        <h1>Abonnement et utilisation</h1>
        <p>Suivez le temps de traitement de votre organisation et gérez votre offre depuis un espace unique.</p>
      </div>
      <span v-if="usage" class="current-plan">Offre {{ usage.plan.name }}</span>
    </header>

    <div v-if="loading" class="state-card"><LoaderCircle class="spin" /> Chargement de votre abonnement…</div>
    <div v-else-if="error" class="state-card error" role="alert">{{ error }}</div>

    <template v-else>
      <div class="usage-grid">
        <article class="usage-card main-usage">
          <div class="card-heading"><span class="card-icon"><Clock3 /></span><div><span>Temps disponible</span><strong>{{ duration(usage.available_seconds) }}</strong></div></div>
          <div class="progress-track"><span :style="{ width: `${percentage}%` }"></span></div>
          <div class="usage-legend">
            <span><i class="used"></i>{{ duration(usage.consumed_seconds) }} utilisé</span>
            <span><i class="reserved"></i>{{ duration(usage.reserved_seconds) }} réservé</span>
            <span>{{ percentage.toFixed(1) }} % consommé</span>
          </div>
        </article>
        <article class="metric-card"><span>Crédit total</span><strong>{{ duration(usage.total_seconds) }}</strong><small>Tous les lots actifs</small></article>
        <article class="metric-card"><span>Renouvellement</span><strong>{{ date(usage.subscription.ends_at) }}</strong><small>{{ usage.subscription.auto_renew ? 'Automatique' : 'Renouvellement manuel' }}</small></article>
      </div>

      <div class="section-heading"><div><span class="eyebrow"><Sparkles /> Offres RuinionAI</span><h2>Une tarification simple et prévisible</h2></div><p>Paiement sécurisé en FCFA avec Paystack.</p></div>
      <div class="plans-grid">
        <article v-for="plan in plans" :key="plan.id" class="plan-card" :class="{ featured: plan.code === 'ESSENTIAL', selected: requestedPlan === plan.code }">
          <span v-if="plan.code === 'ESSENTIAL'" class="recommended">Recommandée</span>
          <h3>{{ plan.name }}</h3>
          <p class="price"><strong>{{ money(plan.price_xof) }}</strong><span>/ {{ plan.billing_interval === 'monthly' ? 'mois' : 'une fois' }}</span></p>
          <ul><li><Check />{{ plan.included_minutes }} minutes incluses</li><li><Check />Jusqu’à {{ plan.max_members }} membre(s)</li><li><Check />Historique des consommations</li></ul>
          <button type="button" :disabled="usage.plan.code === plan.code" @click="choosePlan(plan)">
            <CreditCard /> {{ usage.plan.code === plan.code ? 'Offre actuelle' : 'Continuer vers le paiement' }}
          </button>
        </article>
      </div>

      <p v-if="!provider?.configured" class="provider-note"><ShieldCheck /> La structure de facturation est prête. La connexion Paystack doit encore être ajoutée côté serveur.</p>

      <section class="history-card">
        <div><h2>Historique des paiements</h2><p>Retrouvez ici les transactions confirmées par Paystack.</p></div>
        <div v-if="payments.length" class="payment-list"><div v-for="payment in payments" :key="payment.id"><span>{{ payment.provider_reference }}</span><strong>{{ money(payment.amount_xof) }}</strong><em>{{ payment.status }}</em></div></div>
        <p v-else class="empty-history">Aucun paiement enregistré pour le moment.</p>
      </section>
    </template>
  </section>
</template>

<style scoped>
.billing-page.embedded{padding:0 0 30px!important}
.billing-page{max-width:1240px;margin:0 auto;padding:18px 8px 44px;color:#172033}.page-intro,.section-heading{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;margin-bottom:28px}.eyebrow{display:inline-flex;align-items:center;gap:7px;color:#2563eb;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase}.eyebrow svg{width:16px}.page-intro h1{margin:9px 0 8px;font-size:clamp(30px,4vw,44px);line-height:1.08;letter-spacing:-.045em}.page-intro p,.section-heading p,.history-card p{margin:0;color:#64748b;font-size:14px}.current-plan,.recommended{border-radius:999px;background:#eaf1ff;color:#1d4ed8;padding:8px 13px;font-size:12px;font-weight:800}.state-card,.history-card{border:1px solid #e2e8f0;border-radius:18px;background:#fff;padding:28px;box-shadow:0 8px 30px rgba(15,23,42,.05)}.state-card{display:flex;align-items:center;justify-content:center;gap:10px;min-height:180px}.state-card svg{width:20px}.spin{animation:spin 1s linear infinite}.error{color:#b91c1c;background:#fff7f7}.usage-grid{display:grid;grid-template-columns:2fr 1fr 1fr;gap:16px;margin-bottom:50px}.usage-card,.metric-card,.plan-card{border:1px solid #e2e8f0;border-radius:18px;background:#fff;padding:24px;box-shadow:0 8px 28px rgba(15,23,42,.045)}.main-usage{background:linear-gradient(135deg,#172a55,#1d4ed8);color:#fff;border:0}.card-heading{display:flex;gap:14px;align-items:center}.card-heading>div{display:grid;gap:3px}.card-heading span{color:#bfdbfe;font-size:12px;font-weight:700}.card-heading strong{font-size:28px;letter-spacing:-.03em}.card-icon{display:grid!important;place-items:center;width:44px;height:44px;border-radius:13px;background:#ffffff18}.card-icon svg{width:21px}.progress-track{height:8px;background:#ffffff24;border-radius:99px;margin:26px 0 15px;overflow:hidden}.progress-track span{display:block;height:100%;border-radius:inherit;background:#fff}.usage-legend{display:flex;flex-wrap:wrap;gap:17px;color:#dbeafe;font-size:12px;font-weight:650}.usage-legend span:last-child{margin-left:auto}.usage-legend i{display:inline-block;width:7px;height:7px;border-radius:50%;background:#fff;margin-right:6px}.usage-legend .reserved{background:#7dd3fc}.metric-card{display:flex;flex-direction:column;justify-content:center}.metric-card>span{color:#64748b;font-size:12px;font-weight:750;text-transform:uppercase;letter-spacing:.06em}.metric-card strong{margin:10px 0 4px;font-size:21px;letter-spacing:-.025em}.metric-card small{color:#94a3b8;font-size:12px}.section-heading h2{margin:7px 0 0;font-size:26px;letter-spacing:-.035em}.plans-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.plan-card{position:relative}.plan-card.featured{border-color:#93b4ff;box-shadow:0 16px 40px rgba(37,99,235,.11)}.recommended{position:absolute;right:20px;top:20px}.plan-card h3{margin:0;font-size:20px}.price{display:flex;align-items:baseline;gap:6px;margin:20px 0}.price strong{font-size:29px;letter-spacing:-.04em}.price span{color:#64748b;font-size:13px}.plan-card ul{display:grid;gap:12px;margin:0 0 22px;padding:0;list-style:none;color:#475569;font-size:13px}.plan-card li{display:flex;align-items:center;gap:9px}.plan-card li svg{width:17px;color:#059669}.plan-card button{display:flex;width:100%;align-items:center;justify-content:center;gap:8px;border:0;border-radius:11px;background:#2563eb;color:#fff;padding:12px 16px;font-weight:750}.plan-card button:disabled{background:#e9eef6;color:#8490a3;cursor:not-allowed}.plan-card button svg{width:17px}.provider-note{display:flex;align-items:center;gap:9px;margin:18px 0 36px;border:1px solid #bfdbfe;border-radius:13px;background:#eff6ff;padding:13px 16px;color:#1e40af;font-size:13px;font-weight:650}.provider-note svg{width:18px}.history-card>div:first-child{margin-bottom:20px}.history-card h2{margin:0 0 5px;font-size:20px}.empty-history{border-radius:12px;background:#f8fafc;padding:24px;text-align:center!important}.payment-list{display:grid}.payment-list>div{display:grid;grid-template-columns:1fr auto auto;gap:18px;padding:13px 0;border-top:1px solid #edf1f6;font-size:13px}.payment-list em{font-style:normal;color:#059669;font-weight:750}@keyframes spin{to{transform:rotate(360deg)}}@media(max-width:900px){.usage-grid{grid-template-columns:1fr 1fr}.main-usage{grid-column:1/-1}}@media(max-width:640px){.page-intro,.section-heading{align-items:flex-start;flex-direction:column}.usage-grid,.plans-grid{grid-template-columns:1fr}.usage-legend span:last-child{margin-left:0}.billing-page{padding-inline:0}}
.plan-card.selected{outline:3px solid rgba(37,99,235,.12)}
.billing-page :where(h1,h2,h3){font-weight:600}.billing-page :where(.eyebrow,.current-plan,.recommended,.card-heading strong,.metric-card strong,.plan-card button,.payment-list em){font-weight:650}.billing-page :where(.card-heading span,.metric-card>span){font-weight:600}
</style>
