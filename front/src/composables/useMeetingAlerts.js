import { canShowMeetingAlert, showErrorDialog, showMeetingAlert } from '@/service/dialog'
import { downloadMeetingReport } from '@/service/api'

const READY = 'meeting_report_ready'
const FAILED = 'meeting_processing_failed'
const notificationKey = ({ id, created_at }) => `${id}:${created_at}`

export function useMeetingAlerts({ markRead, openMeeting, openNotifications, openBilling }) {
  const presented = new Set()
  let running = false
  let disposed = false

  async function present(notifications, userId, organizationId) {
    if (disposed || running || !canShowMeetingAlert()) return

    const storageKey = `ruinionai.meeting-alerts.${userId}.${organizationId}`
    try {
      const stored = JSON.parse(window.localStorage.getItem(storageKey) || '[]')
      if (Array.isArray(stored)) stored.forEach((key) => presented.add(key))
    } catch { /* The current page can still deduplicate alerts. */ }

    const pending = notifications.filter((item) =>
      !item.is_read && item.meeting_id && [READY, FAILED].includes(item.kind)
      && !presented.has(notificationKey(item)),
    )
    if (!pending.length) return

    running = true
    for (const item of pending) presented.add(notificationKey(item))
    try {
      window.localStorage.setItem(storageKey, JSON.stringify([...presented].slice(-200)))
    } catch { /* The notification remains available in the bell. */ }

    try {
      if (pending.length > 1) {
        const readyCount = pending.filter((item) => item.kind === READY).length
        const phrases = []
        const failedCount = pending.length - readyCount
        if (readyCount) phrases.push(readyCount === 1
          ? 'Un compte rendu Word est disponible.'
          : `${readyCount} comptes rendus Word sont disponibles.`)
        if (failedCount) phrases.push(failedCount === 1
          ? 'Un traitement est à vérifier.'
          : `${failedCount} traitements sont à vérifier.`)
        const result = await showMeetingAlert({
          title: 'Vos réunions ont du nouveau',
          message: phrases.join(' '),
          type: 'info',
          action: 'Voir les notifications',
        })
        if (!disposed && result.isConfirmed) await openNotifications()
        return
      }

      const [item] = pending
      const ready = item.kind === READY
      const quota = !ready && /— (Votre organisation ne dispose pas d[’']assez de temps|L[’']abonnement de votre organisation a expiré)/i.test(item.message)
      const result = await showMeetingAlert({
        title: item.title,
        message: item.message,
        type: ready ? 'success' : 'warning',
        action: ready ? 'Télécharger le Word' : quota ? 'Abonnement et usage' : 'Voir la réunion',
        secondaryAction: ready || quota ? 'Voir la réunion' : undefined,
      })
      if (disposed || (!result.isConfirmed && !result.isDenied)) return

      if (ready && result.isConfirmed) await downloadMeetingReport(item.meeting_id)
      else if (quota && result.isConfirmed) await openBilling()
      else await openMeeting(item.meeting_id)
      if (!disposed) await markRead(item)
    } catch (error) {
      if (!disposed) void showErrorDialog(error, 'Impossible d’effectuer cette action sur la notification.')
    } finally {
      running = false
    }
  }

  return { present, dispose: () => { disposed = true } }
}
