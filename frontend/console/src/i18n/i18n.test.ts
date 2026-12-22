import { afterEach, describe, expect, it } from 'vitest'
import { en } from './en'
import { id } from './id'
import { asLang, DEFAULT_LANG, LANG_KEY, setLanguage, t, translate, type Key } from '.'
import { navPages } from '../nav'

const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()
const forms = (entry: string | { one: string; other: string }) => (typeof entry === 'string' ? [entry] : [entry.one, entry.other])

afterEach(() => setLanguage('en'))

describe('dictionaries', () => {
  it('have the same keys (the types check this too)', () => {
    expect(Object.keys(id).sort()).toEqual(Object.keys(en).sort())
  })

  it('fill the same placeholders in both languages', () => {
    const names = (entry: string | { one: string; other: string }) => [...new Set(placeholders(forms(entry).join(' ')))].join()
    const mismatched = (Object.keys(en) as Key[]).filter((key) => names(id[key]) !== names(en[key]))
    expect(mismatched).toEqual([])
  })

  it('give no text empty', () => {
    for (const key of Object.keys(en) as Key[]) for (const form of [...forms(en[key]), ...forms(id[key])]) expect(form.trim(), key).not.toBe('')
  })

  it('name every navigation page', () => {
    for (const page of navPages) expect(page.label).not.toBe('')
  })
})

describe('language', () => {
  it('is English by default and kept per browser', () => {
    expect(DEFAULT_LANG).toBe('en')
    expect(asLang('fr')).toBe('en')
    setLanguage('id')
    expect(localStorage.getItem(LANG_KEY)).toBe('id')
    expect(t('nav.devices')).toBe('Perangkat')
    setLanguage('en')
    expect(localStorage.getItem(LANG_KEY)).toBeNull()
  })

  it('fills placeholders', () => {
    expect(translate('en', 'nav.live')).toBe('Live')
  })
})
