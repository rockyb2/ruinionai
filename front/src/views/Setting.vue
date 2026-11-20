<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { Bell, Building2, CalendarDays, Check, CreditCard, FileText, LoaderCircle, LockKeyhole, Pencil, Save, ShieldCheck, UserRound, Users, X } from '@lucide/vue'
import Abonnement from '@/views/Abonnement.vue'
import { getCurrentUser, getOrganizationSettings, updateOrganizationSettings } from '@/service/api'
import { roleLabel } from '@/utils/organization'

const route = useRoute()
const router = useRouter()
const session = ref(null)
const settings = ref(null)
const isLoading = ref(true)
const isSaving = ref(false)
const isEditing = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const sections = [
  { id: 'organisation', label: 'Organisation', icon: Building2 },
  { id: 'abonnement', label: 'Abonnement et usage', icon: CreditCard },
  { id: 'documents', label: 'Documents juridiques', icon: FileText },
]
const form = reactive({ name: '', description: '', invitation_expiration_days: 7, allow_admin_invitations: true, invitation_notifications_enabled: true })

const activeSection = computed(() => {
  const requested = String(route.query.section || 'organisation')
  return sections.some((section) => section.id === requested) ? requested : 'organisation'
})
const user = computed(() => session.value?.user)
const isOwner = computed(() => session.value?.role === 'owner')
const userName = computed(() => [user.value?.first_name, user.value?.last_name].filter(Boolean).join(' ') || 'Utilisateur')
const organizationName = computed(() => settings.value?.name || session.value?.organization?.name || 'Votre organisation')

function normalizedForm() {
  return { name: form.name.trim(), description: form.description.trim(), invitation_expiration_days: Number(form.invitation_expiration_days), allow_admin_invitations: Boolean(form.allow_admin_invitations), invitation_notifications_enabled: Boolean(form.invitation_notifications_enabled) }
}
function normalizedSettings(value = settings.value) {
  return { name: value?.name?.trim() || '', description: value?.description?.trim() || '', invitation_expiration_days: Number(value?.invitation_expiration_days || 7), allow_admin_invitations: Boolean(value?.allow_admin_invitations), invitation_notifications_enabled: Boolean(value?.invitation_notifications_enabled) }
}
const hasChanges = computed(() => JSON.stringify(normalizedForm()) !== JSON.stringify(normalizedSettings()))
function fillForm(value) { Object.assign(form, normalizedSettings(value)) }
function startEditing() { if (isOwner.value) { errorMessage.value = ''; successMessage.value = ''; isEditing.value = true } }
function cancelEditing() { fillForm(settings.value); errorMessage.value = ''; isEditing.value = false }
function canLeaveEditor() { return !isEditing.value || !hasChanges.value || window.confirm('Vos modifications ne sont pas enregistrées. Voulez-vous quitter sans les conserver ?') }
function handleBeforeUnload(event) { if (isEditing.value && hasChanges.value) { event.preventDefault(); event.returnValue = '' } }

async function loadSettings() {
  isLoading.value = true
  errorMessage.value = ''
  try {
    session.value = await getCurrentUser()
    settings.value = await getOrganizationSettings()
    fillForm(settings.value)
  } catch (error) {
    if (error.status === 401) { await router.push('/connexion'); return }
    errorMessage.value = error.message || 'Impossible de charger les paramètres.'
  } finally { isLoading.value = false }
}

async function saveSettings() {
  if (!isOwner.value || !isEditing.value || !hasChanges.value || isSaving.value) return
  if (!form.name.trim()) { errorMessage.value = "Le nom de l’organisation est obligatoire."; return }
  isSaving.value = true
  errorMessage.value = ''
  successMessage.value = ''
  try {
    const payload = normalizedForm()
    settings.value = await updateOrganizationSettings({ ...payload, description: payload.description || null })
    fillForm(settings.value)
    isEditing.value = false
    successMessage.value = 'Les modifications ont bien été enregistrées.'
    session.value = { ...session.value, organization: { ...session.value.organization, name: settings.value.name } }
    window.dispatchEvent(new CustomEvent('organization-updated', { detail: { name: settings.value.name } }))
    window.dispatchEvent(new CustomEvent('ruinion-onboarding-complete', { detail: { step: 'organization_profile' } }))
  } catch (error) {
    errorMessage.value = error.status ? (error.message || 'Impossible d’enregistrer les paramètres.') : 'Connexion impossible. Réessayez dans un instant.'
  } finally { isSaving.value = false }
}

onBeforeRouteUpdate((to) => { if (to.query.section !== route.query.section && !canLeaveEditor()) return false })
onBeforeRouteLeave(() => canLeaveEditor())
onMounted(() => { loadSettings(); window.addEventListener('beforeunload', handleBeforeUnload) })
onBeforeUnmount(() => window.removeEventListener('beforeunload', handleBeforeUnload))
</script>

<template>
  <section class="settings-shell">
    <nav class="settings-breadcrumb" aria-label="Fil d’Ariane"><RouterLink :to="{ name: 'reunion' }">Accueil</RouterLink><span aria-hidden="true">/</span><span aria-current="page">Paramètres</span></nav>
    <header class="settings-heading">
      <div><p class="settings-kicker">Espace de travail</p><h1>Paramètres</h1><p>Gérez votre organisation, votre abonnement et les informations juridiques depuis un même espace.</p></div>
      <div v-if="session" class="workspace-identity"><span>{{ organizationName.slice(0, 1).toUpperCase() }}</span><div><strong>{{ organizationName }}</strong><small>{{ roleLabel(session.role) }}</small></div></div>
    </header>
    <nav class="settings-tabs" aria-label="Sections des paramètres">
      <RouterLink v-for="section in sections" :key="section.id" :to="{ name: 'setting', query: { ...route.query, section: section.id } }" :class="{ active: activeSection === section.id }"><component :is="section.icon" />{{ section.label }}</RouterLink>
    </nav>

    <div v-if="isLoading" class="settings-state" role="status"><LoaderCircle class="animate-spin" />Chargement des paramètres…</div>
    <div v-else-if="errorMessage && !settings" class="settings-state settings-state-error" role="alert"><p>{{ errorMessage }}</p><button type="button" @click="loadSettings">Réessayer</button></div>

    <template v-else>
      <section v-if="activeSection === 'organisation'" class="settings-content">
        <div class="section-title-row"><div><h2>Organisation</h2><p>Les informations et préférences communes à tous les membres.</p></div><button v-if="isOwner && !isEditing" class="secondary-button" type="button" @click="startEditing"><Pencil />Modifier</button></div>
        <form class="settings-grid" @submit.prevent="saveSettings">
          <div class="settings-main-column">
            <article data-tour="organization-settings" class="setting-panel">
              <div class="panel-heading"><span class="panel-icon"><Building2 /></span><div><h3>Informations générales</h3><p>Identité visible dans l’ensemble de votre espace de travail.</p></div></div>
              <div class="field-grid">
                <label><span>Nom de l’organisation</span><input v-model="form.name" maxlength="150" required :readonly="!isEditing" :disabled="isSaving" /></label>
                <label><span>Description <em>Facultatif</em></span><textarea v-model="form.description" maxlength="500" placeholder="Présentez brièvement votre équipe et son activité." :readonly="!isEditing" :disabled="isSaving"></textarea><small v-if="isEditing">{{ form.description.length }}/500 caractères</small></label>
              </div>
            </article>
            <article class="setting-panel">
              <div class="panel-heading"><span class="panel-icon panel-icon-amber"><CalendarDays /></span><div><h3>Invitations</h3><p>Durée des liens et droits accordés aux administrateurs.</p></div></div>
              <label class="select-field"><span>Validité d’un lien d’invitation</span><select v-model.number="form.invitation_expiration_days" :disabled="!isEditing || isSaving"><option :value="1">1 jour</option><option :value="3">3 jours</option><option :value="7">7 jours</option><option :value="14">14 jours</option><option :value="30">30 jours</option></select></label>
              <div class="preference-row"><span class="preference-icon"><Users /></span><div><strong>Invitations par les administrateurs</strong><p>Autoriser les administrateurs à inviter et renouveler les accès des membres.</p></div><button class="switch-control" :class="{ enabled: form.allow_admin_invitations }" type="button" role="switch" :aria-checked="form.allow_admin_invitations" :disabled="!isEditing || isSaving" @click="form.allow_admin_invitations = !form.allow_admin_invitations"><span></span></button></div>
            </article>
          </div>
          <aside class="settings-side-column">
            <article class="setting-panel compact-panel">
              <div class="panel-heading"><span class="panel-icon panel-icon-violet"><Bell /></span><div><h3>Notifications</h3><p>Alertes relatives aux invitations.</p></div></div>
              <div class="preference-row borderless"><div><strong>Activité des invitations</strong><p>Expiration, révocation et acceptation.</p></div><button class="switch-control" :class="{ enabled: form.invitation_notifications_enabled }" type="button" role="switch" :aria-checked="form.invitation_notifications_enabled" :disabled="!isEditing || isSaving" @click="form.invitation_notifications_enabled = !form.invitation_notifications_enabled"><span></span></button></div>
            </article>
            <article class="setting-panel compact-panel">
              <div class="panel-heading"><span class="panel-icon panel-icon-green"><UserRound /></span><div><h3>Votre accès</h3><p>{{ userName }}</p></div></div>
              <dl class="access-list"><div><dt>Adresse e-mail</dt><dd>{{ user?.email }}</dd></div><div><dt>Rôle</dt><dd>{{ roleLabel(session?.role) }}</dd></div></dl>
              <p v-if="!isOwner" class="permission-note"><LockKeyhole />Seul le propriétaire peut modifier les paramètres de l’organisation.</p><p v-else class="permission-note owner-note"><ShieldCheck />Vous disposez des droits de modification de cet espace.</p>
            </article>
          </aside>
          <div v-if="isEditing" class="save-bar"><div><strong>{{ hasChanges ? 'Modifications non enregistrées' : 'Aucune modification' }}</strong><span>{{ hasChanges ? 'Enregistrez pour appliquer ces changements à votre organisation.' : 'Vos paramètres sont à jour.' }}</span></div><div class="save-actions"><button class="cancel-button" type="button" :disabled="isSaving" @click="cancelEditing"><X />Annuler</button><button data-tour="organization-save" class="primary-button" type="submit" :disabled="!hasChanges || isSaving"><LoaderCircle v-if="isSaving" class="animate-spin" /><Save v-else />{{ isSaving ? 'Enregistrement…' : 'Enregistrer' }}</button></div></div>
        </form>
        <p v-if="errorMessage" class="feedback error-feedback" role="alert">{{ errorMessage }}</p><p v-if="successMessage" class="feedback success-feedback" role="status"><Check />{{ successMessage }}</p>
      </section>
      <section v-else-if="activeSection === 'abonnement'" class="settings-content"><Abonnement embedded /></section>
      <section v-else class="settings-content legal-settings">
        <div class="section-title-row"><div><h2>Documents juridiques</h2><p>Des informations claires sur vos données et les règles d’utilisation du service.</p></div></div>
        <div class="legal-grid">
          <RouterLink :to="{ name: 'politique-confidentialite', query: { from: 'settings' } }" class="legal-card"><span class="panel-icon"><ShieldCheck /></span><div><small>Protection des données</small><h3>Politique de confidentialité</h3><p>Données collectées, traitements, sécurité, conservation et exercice de vos droits.</p><strong>Consulter le document</strong></div></RouterLink>
          <RouterLink :to="{ name: 'conditions-utilisation', query: { from: 'settings' } }" class="legal-card"><span class="panel-icon panel-icon-violet"><FileText /></span><div><small>Cadre contractuel</small><h3>Conditions d’utilisation</h3><p>Responsabilités, usages autorisés, fonctionnement du service et règles applicables.</p><strong>Consulter le document</strong></div></RouterLink>
        </div>
        <div class="legal-assurance"><ShieldCheck /><div><strong>Des documents accessibles à tout moment</strong><p>Ces pages sont publiques afin que chaque utilisateur puisse les consulter avant ou après la création d’un compte.</p></div></div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.settings-shell{max-width:1260px;margin:0 auto;padding:10px 8px 56px;color:#162033}.settings-breadcrumb{display:flex;align-items:center;gap:9px;margin-bottom:18px;color:#94a3b8;font-size:13px;font-weight:650}.settings-breadcrumb a{color:#64748b}.settings-breadcrumb a:hover{color:#2563eb}.settings-heading{display:flex;align-items:center;justify-content:space-between;gap:28px}.settings-kicker{margin:0 0 7px;color:#2563eb;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase}.settings-heading h1{margin:0;font-size:clamp(30px,4vw,42px);line-height:1.1;letter-spacing:-.045em}.settings-heading>div>p:last-child{max-width:680px;margin:10px 0 0;color:#64748b;font-size:15px;line-height:1.6}.workspace-identity{display:flex;align-items:center;gap:12px;min-width:230px;border:1px solid #e2e8f0;border-radius:16px;background:#fff;padding:12px 15px;box-shadow:0 7px 24px rgba(15,23,42,.04)}.workspace-identity>span{display:grid;width:40px;height:40px;place-items:center;border-radius:12px;background:#eaf1ff;color:#1d4ed8;font-weight:850}.workspace-identity div{display:grid;min-width:0}.workspace-identity strong{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px}.workspace-identity small{margin-top:2px;color:#94a3b8;font-size:12px}.settings-tabs{display:flex;gap:6px;margin:28px 0;border-bottom:1px solid #e2e8f0}.settings-tabs a{display:flex;align-items:center;gap:8px;margin-bottom:-1px;border-bottom:2px solid transparent;padding:13px 16px;color:#64748b;font-size:14px;font-weight:750}.settings-tabs a:hover{color:#1e3a8a}.settings-tabs a.active{border-color:#2563eb;color:#1d4ed8}.settings-tabs svg{width:18px;height:18px}.settings-state{display:flex;min-height:190px;align-items:center;justify-content:center;gap:10px;border:1px solid #e2e8f0;border-radius:18px;background:#fff;color:#64748b;font-size:14px;font-weight:700}.settings-state svg{width:20px}.settings-state-error{flex-direction:column;color:#b91c1c}.settings-state button{border:1px solid #fecaca;border-radius:10px;background:#fff;padding:9px 14px;font-weight:750}.section-title-row{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;margin-bottom:18px}.section-title-row h2{margin:0;font-size:23px;letter-spacing:-.03em}.section-title-row p{margin:6px 0 0;color:#64748b;font-size:14px}.secondary-button,.primary-button,.cancel-button{display:inline-flex;align-items:center;justify-content:center;gap:8px;border-radius:11px;padding:10px 15px;font-size:14px;font-weight:750}.secondary-button{border:1px solid #cbd5e1;background:#fff;color:#334155}.secondary-button:hover{border-color:#93c5fd;color:#1d4ed8}.secondary-button svg,.primary-button svg,.cancel-button svg{width:17px;height:17px}.settings-grid{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(300px,.75fr);gap:18px}.settings-main-column,.settings-side-column{display:grid;align-content:start;gap:18px}.setting-panel{border:1px solid #e2e8f0;border-radius:18px;background:#fff;padding:24px;box-shadow:0 8px 25px rgba(15,23,42,.035)}.panel-heading{display:flex;align-items:flex-start;gap:13px}.panel-heading h3{margin:2px 0 0;font-size:17px;letter-spacing:-.018em}.panel-heading p{margin:5px 0 0;color:#64748b;font-size:13px;line-height:1.5}.panel-icon{display:grid;width:42px;height:42px;flex:0 0 auto;place-items:center;border-radius:12px;background:#eaf1ff;color:#2563eb}.panel-icon svg{width:20px;height:20px}.panel-icon-amber{background:#fff7e6;color:#d97706}.panel-icon-violet{background:#f3efff;color:#7c3aed}.panel-icon-green{background:#eafaf4;color:#059669}.field-grid{display:grid;gap:20px;margin-top:25px}.field-grid label,.select-field{display:grid;gap:8px}.field-grid label>span,.select-field>span{color:#334155;font-size:14px;font-weight:750}.field-grid em{margin-left:8px;border-radius:999px;background:#f1f5f9;padding:4px 8px;color:#64748b;font-size:10px;font-style:normal;font-weight:750;text-transform:uppercase}.field-grid input,.field-grid textarea,.select-field select{width:100%;border:1px solid #dbe3ee;border-radius:11px;background:#fff;padding:12px 13px;color:#1e293b;font:inherit;font-size:14px;outline:none;transition:.18s}.field-grid input{height:46px}.field-grid textarea{min-height:112px;resize:vertical;line-height:1.55}.field-grid input:read-only,.field-grid textarea:read-only{border-color:transparent;background:#f8fafc;color:#334155}.field-grid input:focus,.field-grid textarea:focus,.select-field select:focus{border-color:#60a5fa;box-shadow:0 0 0 3px rgba(59,130,246,.12)}.field-grid small{text-align:right;color:#94a3b8;font-size:11px}.select-field{margin-top:24px}.select-field select{height:46px}.select-field select:disabled{background:#f8fafc;color:#475569;opacity:1}.preference-row{display:flex;align-items:center;gap:13px;margin-top:20px;border-top:1px solid #eef2f7;padding-top:20px}.preference-row.borderless{border:0;padding:0}.preference-icon{display:grid;width:36px;height:36px;flex:0 0 auto;place-items:center;border-radius:10px;background:#f1f5f9;color:#475569}.preference-icon svg{width:18px}.preference-row>div{min-width:0;flex:1}.preference-row strong{font-size:14px}.preference-row p{margin:4px 0 0;color:#64748b;font-size:12px;line-height:1.5}.switch-control{position:relative;width:44px;height:25px;flex:0 0 auto;border:0;border-radius:999px;background:#cbd5e1;transition:.18s}.switch-control span{position:absolute;top:3px;left:3px;width:19px;height:19px;border-radius:50%;background:#fff;box-shadow:0 1px 4px rgba(15,23,42,.25);transition:.18s}.switch-control.enabled{background:#2563eb}.switch-control.enabled span{transform:translateX(19px)}.switch-control:disabled{cursor:not-allowed;opacity:.65}.access-list{display:grid;gap:10px;margin:20px 0 0}.access-list>div{border-radius:11px;background:#f8fafc;padding:12px 14px}.access-list dt{color:#94a3b8;font-size:10px;font-weight:800;letter-spacing:.06em;text-transform:uppercase}.access-list dd{overflow-wrap:anywhere;margin:4px 0 0;color:#334155;font-size:13px;font-weight:750}.permission-note{display:flex;gap:8px;margin:14px 0 0;border-radius:11px;background:#fff8e8;padding:12px;color:#92400e;font-size:12px;font-weight:650;line-height:1.5}.permission-note svg{width:16px;flex:0 0 auto}.owner-note{background:#eff6ff;color:#1e40af}.save-bar{grid-column:1/-1;display:flex;align-items:center;justify-content:space-between;gap:20px;position:sticky;bottom:16px;z-index:5;border:1px solid #dbe3ee;border-radius:16px;background:rgba(255,255,255,.96);padding:14px 16px;box-shadow:0 18px 45px rgba(15,23,42,.13);backdrop-filter:blur(12px)}.save-bar>div:first-child{display:grid;gap:3px}.save-bar strong{font-size:13px}.save-bar span{color:#64748b;font-size:12px}.save-actions{display:flex;gap:9px}.cancel-button{border:1px solid #dbe3ee;background:#fff;color:#475569}.primary-button{border:1px solid #2563eb;background:#2563eb;color:#fff}.primary-button:disabled{border-color:#cbd5e1;background:#cbd5e1;cursor:not-allowed}.feedback{display:flex;align-items:center;gap:8px;margin-top:16px;border-radius:12px;padding:12px 15px;font-size:13px;font-weight:700}.feedback svg{width:18px}.success-feedback{border:1px solid #a7f3d0;background:#ecfdf5;color:#047857}.error-feedback{border:1px solid #fecaca;background:#fef2f2;color:#b91c1c}.legal-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.legal-card{display:flex;gap:17px;border:1px solid #e2e8f0;border-radius:18px;background:#fff;padding:26px;color:inherit;box-shadow:0 8px 25px rgba(15,23,42,.035);transition:.2s}.legal-card:hover{transform:translateY(-2px);border-color:#bfdbfe;box-shadow:0 14px 32px rgba(15,23,42,.07)}.legal-card small{color:#2563eb;font-size:11px;font-weight:800;letter-spacing:.08em;text-transform:uppercase}.legal-card h3{margin:7px 0 8px;font-size:18px}.legal-card p{margin:0;color:#64748b;font-size:13px;line-height:1.65}.legal-card strong{display:inline-block;margin-top:18px;color:#1d4ed8;font-size:13px}.legal-assurance{display:flex;gap:14px;margin-top:18px;border:1px solid #dbeafe;border-radius:16px;background:#f8fbff;padding:20px;color:#1e3a8a}.legal-assurance>svg{width:22px;flex:0 0 auto}.legal-assurance strong{font-size:14px}.legal-assurance p{margin:5px 0 0;color:#526784;font-size:13px;line-height:1.55}@media(max-width:900px){.settings-grid{grid-template-columns:1fr}.workspace-identity{display:none}}@media(max-width:680px){.settings-shell{padding-inline:0}.settings-heading h1{font-size:30px}.settings-tabs{overflow-x:auto}.settings-tabs a{flex:0 0 auto;padding-inline:11px}.settings-tabs svg{display:none}.legal-grid{grid-template-columns:1fr}.save-bar{align-items:stretch;flex-direction:column}.save-actions{display:grid;grid-template-columns:1fr 1fr}.legal-card{padding:20px}.section-title-row{align-items:stretch;flex-direction:column}.secondary-button{align-self:flex-start}}
</style>
