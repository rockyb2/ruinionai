export const POST_AUTH_REDIRECT_KEY = 'ruinionai.post_auth_redirect'

export function safeInternalRedirect(value, fallback = '/réunion') {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//')) {
    return fallback
  }

  try {
    const url = new URL(value, window.location.origin)
    return url.origin === window.location.origin
      ? `${url.pathname}${url.search}${url.hash}`
      : fallback
  } catch {
    return fallback
  }
}

export function rememberPostAuthRedirect(value) {
  const redirect = safeInternalRedirect(value, '')
  if (redirect) window.localStorage.setItem(POST_AUTH_REDIRECT_KEY, redirect)
  return redirect
}

export function consumePostAuthRedirect(fallback = '/réunion') {
  const value = window.localStorage.getItem(POST_AUTH_REDIRECT_KEY)
  window.localStorage.removeItem(POST_AUTH_REDIRECT_KEY)
  return safeInternalRedirect(value, fallback)
}
