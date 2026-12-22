import { ApiError } from '../api/http'

/** The text to show for a failed action: the API's detail when it gave one. Error codes
 * (docs/API.md "Error codes") get their own words here once the console translates them. */
export function errorText(e: unknown): string {
  if (e instanceof ApiError) return e.detail
  return e instanceof Error ? e.message : String(e)
}
