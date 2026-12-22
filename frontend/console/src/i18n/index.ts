import { ref } from 'vue'
import { en, type Dict, type Entry } from './en'
import { id } from './id'

/**
 * The console's language (as order-checker's i18n). English by default; the choice is kept per
 * browser (routers has no accounts yet, Q8). `en.ts` holds every key; `id.ts` is typed against it.
 */
export type Lang = 'en' | 'id'
export type Key = keyof Dict
export type Params = Record<string, string | number>

export const DEFAULT_LANG: Lang = 'en'
export const LANG_KEY = 'rt.console.lang'
/** Each language named in itself, so it is found whichever language is on. */
export const languages: Array<{ key: Lang; label: string }> = [
  { key: 'en', label: 'English' },
  { key: 'id', label: 'Bahasa Indonesia' },
]
const dicts: Record<Lang, Dict> = { en, id }

export function asLang(value: unknown): Lang {
  return value === 'id' ? 'id' : DEFAULT_LANG
}

function readLang(): Lang {
  try {
    return asLang(localStorage.getItem(LANG_KEY))
  } catch {
    return DEFAULT_LANG
  }
}

const lang = ref<Lang>(readLang())

/** Shared state: App.vue applies it (Naive UI locale, `<html lang>`), the shell's menu sets it. */
export function useLanguage() {
  return { lang, setLanguage }
}

export function setLanguage(next: Lang) {
  lang.value = next
  try {
    if (next === DEFAULT_LANG) localStorage.removeItem(LANG_KEY)
    else localStorage.setItem(LANG_KEY, next)
  } catch {
    // Storage blocked: the choice lasts until the page reloads.
  }
}

function pick(entry: Entry, params?: Params): string {
  if (typeof entry === 'string') return entry
  return Number(params?.count) === 1 ? entry.one : entry.other
}

/** The text of [key] in [language], `{name}` filled from [params]. */
export function translate(language: Lang, key: Key, params?: Params): string {
  const text = pick(dicts[language][key], params)
  return params ? text.replace(/\{(\w+)\}/g, (all, name: string) => (name in params ? String(params[name]) : all)) : text
}

/** The text of [key] in the current language; reactive inside a template or `computed`. */
export function t(key: Key, params?: Params): string {
  return translate(lang.value, key, params)
}
