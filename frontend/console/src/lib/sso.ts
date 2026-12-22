import { ApiError } from '../api/http'
import { t } from '../i18n'

/**
 * The one-time code order-checker's console hands over as `/sso#code=<code>` (plan T2.4,
 * UNIFIED_LOGIN_SPEC §10), or null on any other page. The code sits in the fragment, so it is
 * never sent to a server or in a `Referer`; the caller removes it from the address bar at once.
 */
export function ssoCode(pathname: string, hash: string): string | null {
  if (!pathname.replace(/\/+$/, '').endsWith('/sso')) return null
  const code = new URLSearchParams(hash.replace(/^#/, '')).get('code')
  return code ? code : null
}

/** Why the handed-over login didn't work, in the console's words. */
export function ssoErrorText(e: unknown): string {
  const code = e instanceof ApiError ? e.code : null
  if (code === 'sso_code_invalid') return t('sso.invalid')
  if (code === 'sso_unavailable') return t('sso.unavailable')
  if (code === 'sso_not_configured') return t('sso.notConfigured')
  return t('sso.failed')
}
