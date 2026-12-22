import { HttpClient } from './http'
import { useSession } from '../stores/session'
import type { components } from './schema'

/** The API's schemas, generated from backend/openapi/admin.json (`npm run gen:api`). */
export type Schemas = components['schemas']

let client: HttpClient | null = null

/** The app's API client, bound to the session store (create after Pinia is installed). */
export function api(): HttpClient {
  client ??= new HttpClient(useSession().tokenSource())
  return client
}

/** A shift photo for an <img>: the token goes in the query, as <img> sends no header. */
export function photoUrl(id: number): string {
  return `/api/admin/photos/${id}?token=${encodeURIComponent(useSession().token ?? '')}`
}
