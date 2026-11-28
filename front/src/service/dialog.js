import Swal from 'sweetalert2'

const STATIC_ICONS = {
  success: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg>',
  error: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><path d="m18 6-12 12M6 6l12 12"/></svg>',
  warning: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><path d="M12 8v5m0 3h.01"/><circle cx="12" cy="12" r="10"/></svg>',
  info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 11v5m0-8h.01"/></svg>',
}

function staticIcon(type) {
  return STATIC_ICONS[type] || STATIC_ICONS.info
}

const STATUS_CONTENT = {
  400: {
    title: 'Informations incorrectes',
    message: 'Certaines informations envoyées ne sont pas valides. Vérifiez-les puis réessayez.',
  },
  401: {
    title: 'Connexion requise',
    message: 'Votre session a expiré. Reconnectez-vous pour continuer.',
  },
  402: {
    title: 'Abonnement ou quota insuffisant',
    message: 'Consultez Abonnement et usage dans les paramètres de votre organisation.',
  },
  403: {
    title: 'Accès refusé',
    message: "Vous n’avez pas l’autorisation d’effectuer cette action.",
  },
  404: {
    title: 'Élément introuvable',
    message: 'La ressource demandée n’existe plus ou a été déplacée.',
  },
  409: {
    title: 'Action impossible',
    message: 'Cette action entre en conflit avec des informations déjà enregistrées.',
  },
  413: {
    title: 'Fichier trop volumineux',
    message: 'Le fichier dépasse la taille autorisée. Choisissez un fichier plus léger.',
  },
  422: {
    title: 'Informations à corriger',
    message: 'Vérifiez les champs du formulaire puis réessayez.',
  },
  429: {
    title: 'Trop de tentatives',
    message: 'Patientez quelques minutes avant de réessayer.',
  },
}

const TECHNICAL_MESSAGE = /failed to fetch|networkerror|load failed|internal server error|unexpected token|traceback|typeerror|syntaxerror|^not found$|^field required$/i

function cleanMessage(value) {
  const message = typeof value === 'string' ? value.trim() : ''
  return message && !TECHNICAL_MESSAGE.test(message) ? message : ''
}

export function describeError(error, fallbackMessage = '') {
  const status = Number(error?.status || error?.response?.status || 0)
  const statusContent = STATUS_CONTENT[status]
  const suppliedMessage = cleanMessage(error?.message)
  const fallback = cleanMessage(fallbackMessage)

  if (error?.code === 'EMAIL_NOT_VERIFIED') {
    return {
      title: 'Adresse e-mail non vérifiée',
      message: 'Ouvrez le lien reçu par e-mail. Vous pouvez aussi demander un nouvel e-mail depuis la page de connexion.',
    }
  }

  if (!status && !suppliedMessage) {
    return {
      title: 'Connexion impossible',
      message: [fallback, 'Vérifiez votre connexion Internet puis réessayez.'].filter(Boolean).join(' '),
    }
  }

  if (status >= 500) {
    return {
      title: 'Service momentanément indisponible',
      message: [fallback, 'Réessayez dans quelques instants.'].filter(Boolean).join(' '),
    }
  }

  return {
    title: statusContent?.title || 'Action impossible',
    message: suppliedMessage || statusContent?.message || fallback || 'Une erreur inattendue est survenue. Réessayez.',
  }
}

const baseOptions = {
  buttonsStyling: false,
  confirmButtonText: 'J’ai compris',
  showClass: { popup: '', backdrop: '', icon: '' },
  hideClass: { popup: '', backdrop: '', icon: '' },
  customClass: {
    container: 'ruinion-dialog-container',
    popup: 'ruinion-dialog',
    icon: 'ruinion-dialog-icon',
    title: 'ruinion-dialog-title',
    htmlContainer: 'ruinion-dialog-message',
    actions: 'ruinion-dialog-actions',
    confirmButton: 'ruinion-dialog-confirm',
  },
  heightAuto: false,
  returnFocus: true,
}

function openDialog(options) {
  const nativeDialog = document.querySelector('dialog:modal')
  return Swal.fire({
    ...baseOptions,
    ...(nativeDialog ? { target: nativeDialog, keydownListenerCapture: true } : {}),
    ...options,
  })
}

export function showErrorDialog(error, fallbackMessage = '', { title } = {}) {
  if (error?.name === 'AbortError') return
  const content = describeError(error, fallbackMessage)
  return openDialog({
    icon: 'error',
    iconHtml: staticIcon('error'),
    titleText: title || content.title,
    text: content.message,
  })
}

export async function confirmAction({ title, message, confirmLabel }) {
  const result = await openDialog({
    icon: 'warning',
    iconHtml: staticIcon('warning'),
    titleText: title,
    text: message,
    showCancelButton: true,
    focusCancel: true,
    allowOutsideClick: false,
    confirmButtonText: confirmLabel,
    cancelButtonText: 'Annuler',
    customClass: { ...baseOptions.customClass, cancelButton: 'ruinion-dialog-cancel' },
  })
  return result.isConfirmed
}

export function canShowMeetingAlert() {
  return document.visibilityState === 'visible'
    && !Swal.getPopup()
    && !document.querySelector('dialog:modal')
}

export function showMeetingAlert({ title, message, type, action, secondaryAction }) {
  return openDialog({
    icon: type,
    iconHtml: staticIcon(type),
    titleText: title,
    text: message,
    confirmButtonText: action,
    showDenyButton: Boolean(secondaryAction),
    denyButtonText: secondaryAction,
    showCancelButton: true,
    cancelButtonText: 'Plus tard',
    customClass: {
      ...baseOptions.customClass,
      denyButton: 'ruinion-dialog-cancel',
      cancelButton: 'ruinion-dialog-cancel',
    },
  })
}

export function showFeedbackDialog(message, options = {}) {
  const type = options.type || 'success'
  return openDialog({
    icon: type,
    iconHtml: staticIcon(type),
    titleText: options.title || (type === 'error' ? 'Action impossible' : 'Action terminée'),
    text: message,
    confirmButtonText: options.confirmButtonText || baseOptions.confirmButtonText,
  })
}
