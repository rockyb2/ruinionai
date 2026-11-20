<script setup>
import logo from '@/assets/logo.png'
import { isAuthenticated } from '@/service/api'

defineProps({ embedded: { type: Boolean, default: false } })

const updatedAt = '20 novembre 2026'
const hasSession = isAuthenticated()
const returnRoute = hasSession ? { name: 'setting', query: { section: 'documents' } } : { name: 'login' }
const returnLabel = hasSession ? 'Retour aux paramètres' : 'Retour à la connexion'
const sections = [
  { id: 'editeur', label: 'Éditeur et service' },
  { id: 'compte', label: 'Compte et sécurité' },
  { id: 'enregistrements', label: 'Enregistrements' },
  { id: 'usages', label: 'Usages interdits' },
  { id: 'resultats', label: 'Résultats générés' },
  { id: 'abonnement', label: 'Abonnement' },
  { id: 'disponibilite', label: 'Disponibilité' },
  { id: 'droit', label: 'Droit applicable' },
]
function scrollToSection(id) { document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }
</script>

<template>
  <main :class="embedded ? 'bg-white text-slate-700' : 'min-h-screen bg-slate-50 text-slate-700'">
    <header v-if="!embedded" class="legal-header">
      <div class="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-5 sm:px-8">
        <RouterLink :to="hasSession ? { name: 'reunion' } : { name: 'login' }"><img :src="logo" alt="Ruinion AI" class="h-12 w-auto max-w-[210px] object-contain" /></RouterLink>
        <RouterLink :to="returnRoute" class="return-link">{{ returnLabel }}</RouterLink>
      </div>
    </header>

    <section class="legal-hero" :class="embedded ? 'embedded' : ''">
      <div class="mx-auto max-w-6xl px-5 sm:px-8" :class="embedded ? 'py-8' : 'py-14 sm:py-20'">
        <nav v-if="!embedded" class="legal-breadcrumb" aria-label="Fil d’Ariane"><RouterLink :to="returnRoute">{{ hasSession ? 'Paramètres' : 'Connexion' }}</RouterLink><span aria-hidden="true">/</span><span aria-current="page">Conditions d’utilisation</span></nav>
        <p class="legal-kicker">Cadre d’utilisation</p>
        <h1>Conditions d’utilisation</h1>
        <p class="legal-summary">Ces conditions définissent les règles applicables à l’accès à RuinionAI, à l’enregistrement des réunions et à l’utilisation des contenus générés.</p>
        <div class="version-line"><span>Version en vigueur</span><strong>{{ updatedAt }}</strong></div>
      </div>
    </section>

    <div class="legal-layout mx-auto grid max-w-6xl gap-8 px-5 py-10 sm:px-8 lg:grid-cols-[240px_minmax(0,1fr)] lg:py-14">
      <aside v-if="!embedded" class="legal-toc">
        <strong>Dans ce document</strong>
        <nav aria-label="Sommaire des conditions"><button v-for="section in sections" :key="section.id" type="button" @click="scrollToSection(section.id)">{{ section.label }}</button></nav>
      </aside>

      <article class="legal-document">
        <section id="editeur"><span>01</span><div><h2>Éditeur et objet du service</h2><p>RuinionAI est exploité par <strong>Jonathan Zadi Charles</strong>, situé à <strong>Abidjan</strong> et joignable à <strong>jonathandev225@gmail.com</strong> ou au <strong>+225 05 64 21 85 67</strong>.</p><p>Le service permet d’enregistrer ou d’importer un audio, de le transcrire, de produire un résumé et un compte rendu, puis de partager ces résultats avec les membres autorisés d’une organisation.</p></div></section>
        <section id="compte"><span>02</span><div><h2>Compte et sécurité</h2><p>L’utilisateur fournit des informations exactes, protège son mot de passe et informe sans délai RuinionAI de toute utilisation non autorisée. Les actions réalisées avec son compte sont présumées avoir été effectuées par lui jusqu’au signalement d’un incident.</p></div></section>
        <section id="enregistrements"><span>03</span><div><h2>Enregistrement des réunions</h2><p>L’utilisateur est responsable de la licéité de l’enregistrement. Avant de démarrer ou d’importer un audio, il informe les participants de l’enregistrement, de sa finalité, de ses destinataires et de sa conservation, puis obtient leur accord lorsque celui-ci est requis.</p></div></section>
        <section id="usages"><span>04</span><div><h2>Utilisations interdites</h2><ul><li>enregistrer illégalement ou à l’insu d’une personne ;</li><li>téléverser un contenu que l’utilisateur n’est pas autorisé à traiter ;</li><li>utiliser le service pour nuire, frauder, harceler ou violer les droits d’un tiers ;</li><li>contourner les contrôles d’accès ou rechercher une vulnérabilité sans autorisation ;</li><li>partager ses accès ou tenter d’accéder aux données d’une autre organisation.</li></ul></div></section>
        <section id="resultats"><span>05</span><div><h2>Résultats générés par l’intelligence artificielle</h2><p>Les transcriptions et résumés peuvent contenir des erreurs ou des omissions. L’utilisateur doit vérifier les résultats avant toute décision, diffusion ou utilisation professionnelle. RuinionAI ne remplace pas un conseil juridique, médical, financier ou professionnel qualifié.</p><p>Le traitement des données est détaillé dans la <RouterLink :to="{ name: 'politique-confidentialite' }">politique de confidentialité</RouterLink>.</p></div></section>
        <section id="abonnement"><span>06</span><div><h2>Abonnement, paiement et limites d’usage</h2><p>Les offres, volumes inclus, prix et durées applicables sont présentés avant la validation du paiement. Les minutes sont décomptées selon le traitement effectivement réalisé. Toute évolution tarifaire s’applique pour l’avenir et est communiquée avant un nouveau paiement.</p></div></section>
        <section id="disponibilite"><span>07</span><div><h2>Disponibilité, évolution et suspension</h2><p>Le service peut être interrompu pour maintenance, sécurité ou incident fournisseur. Les fonctionnalités, modèles d’IA et limites techniques peuvent évoluer. Un compte peut être suspendu en cas de risque de sécurité, d’utilisation interdite ou de violation de ces conditions.</p></div></section>
        <section id="droit"><span>08</span><div><h2>Droit applicable</h2><p>Ces conditions sont régies par le droit ivoirien, sous réserve des règles impératives applicables. Les parties chercheront d’abord une solution amiable avant de saisir la juridiction compétente.</p><p>L’utilisateur peut demander l’accès, la rectification ou la suppression de ses données dans les conditions décrites par la politique de confidentialité.</p></div></section>
      </article>
    </div>
  </main>
</template>

<style scoped>
.legal-header{border-bottom:1px solid #e2e8f0;background:#fff}.return-link{border:1px solid #dbe3ee;border-radius:11px;padding:10px 14px;color:#475569;font-size:14px;font-weight:750}.return-link:hover{border-color:#bfdbfe;color:#2563eb}.legal-hero{border-bottom:1px solid #dbeafe;background:linear-gradient(135deg,#eef5ff 0%,#fff 58%,#f2f5ff 100%)}.legal-hero.embedded{border-bottom:1px solid #eef2f7;background:#fff}.legal-breadcrumb{display:flex;align-items:center;gap:9px;margin-bottom:30px;color:#64748b;font-size:13px;font-weight:700}.legal-breadcrumb a{color:#2563eb}.legal-kicker{margin:0;color:#2563eb;font-size:12px;font-weight:850;letter-spacing:.15em;text-transform:uppercase}.legal-hero h1{max-width:780px;margin:13px 0 0;color:#0f172a;font-size:clamp(36px,5vw,58px);line-height:1.06;letter-spacing:-.05em}.legal-summary{max-width:760px;margin:20px 0 0;color:#52627a;font-size:17px;line-height:1.75}.version-line{display:flex;gap:9px;margin-top:25px;color:#64748b;font-size:13px}.version-line strong{color:#334155}.legal-toc{height:fit-content;position:sticky;top:24px;border:1px solid #e2e8f0;border-radius:16px;background:#fff;padding:19px;box-shadow:0 8px 25px rgba(15,23,42,.035)}.legal-toc>strong{color:#0f172a;font-size:14px}.legal-toc nav{display:grid;gap:3px;margin-top:13px}.legal-toc button{border:0;border-radius:8px;background:transparent;padding:8px 9px;text-align:left;color:#64748b;font-size:13px;font-weight:650}.legal-toc button:hover{background:#eff6ff;color:#1d4ed8}.legal-document{overflow:hidden;border:1px solid #e2e8f0;border-radius:20px;background:#fff;box-shadow:0 18px 45px rgba(15,23,42,.055)}.legal-document>section{display:grid;grid-template-columns:38px minmax(0,1fr);gap:18px;scroll-margin-top:24px;padding:30px;border-bottom:1px solid #e9eef5}.legal-document>section:last-child{border-bottom:0}.legal-document>section>span{display:grid;width:34px;height:34px;place-items:center;border-radius:10px;background:#edf4ff;color:#2563eb;font-size:11px;font-weight:850}.legal-document h2{margin:2px 0 0;color:#0f172a;font-size:21px;letter-spacing:-.025em}.legal-document p,.legal-document ul{margin:14px 0 0;color:#52627a;font-size:15px;line-height:1.8}.legal-document ul{padding-left:20px;list-style:disc}.legal-document li+li{margin-top:7px}.legal-document a{color:#2563eb;font-weight:750}.legal-document strong{color:#334155}@media(max-width:1023px){.legal-layout{display:block}.legal-document{margin-top:0}}@media(max-width:640px){.legal-hero h1{font-size:36px}.legal-summary{font-size:16px}.legal-document>section{grid-template-columns:1fr;padding:22px}.return-link{font-size:12px;padding:9px 11px}}
.legal-hero h1,.legal-document h2{font-weight:600}.legal-header :where(.return-link),.legal-hero :where(.legal-breadcrumb,.legal-kicker,.version-line strong),.legal-toc :where(strong,button),.legal-document :where(section>span,a,strong){font-weight:650}
</style>
