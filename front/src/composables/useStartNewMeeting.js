import { useRouter } from 'vue-router'

import { useMeetingDraftStore } from '@/stores/meetingDraft'
import { audioDraftKey, deleteAudioDraft, readAudioDraft } from '@/service/audioDraft'
import { getAuthToken } from '@/service/api'
import { confirmAction, showErrorDialog } from '@/service/dialog'

let starting = false

/**
 * Démarre un formulaire réellement vierge, même si l'utilisateur se trouve
 * déjà sur la page de création.
 */
export function useStartNewMeeting() {
  const router = useRouter()
  const meetingDraft = useMeetingDraftStore()

  return async function startNewMeeting() {
    if (starting) return
    starting = true
    const draftKey = audioDraftKey(getAuthToken())
    const canStart = () => {
      if (!meetingDraft.audioBusy) return true
      void showErrorDialog(new Error('Terminez ou mettez en pause l’enregistrement, ou attendez la fin de l’envoi en cours.'))
      return false
    }
    try {
      if (!canStart()) return
      if (router.currentRoute.value.name !== 'reunion') meetingDraft.restore()
      const savedAudio = draftKey ? await readAudioDraft(draftKey).catch(() => null) : null
      if (!canStart()) return
      if (meetingDraft.hasDraft || meetingDraft.hasLocalAudio || savedAudio?.segments?.length) {
        const confirmed = await confirmAction({
          title: 'Commencer une nouvelle réunion ?',
          message: 'Les informations et l’audio du brouillon actuel seront effacés de cet appareil.',
          confirmLabel: 'Effacer et continuer',
        })
        if (!confirmed || !canStart()) return
      }

      if (draftKey && savedAudio) await deleteAudioDraft(draftKey)
      meetingDraft.clear()
      await router.push({ name: 'reunion', query: { nouveau: Date.now().toString() } })
    } catch (error) {
      void showErrorDialog(error, 'Impossible d’ouvrir une nouvelle réunion.')
    } finally {
      starting = false
    }
  }
}
