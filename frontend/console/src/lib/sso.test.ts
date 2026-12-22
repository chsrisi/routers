import { describe, expect, it } from 'vitest'
import { ApiError } from '../api/http'
import { ssoCode, ssoErrorText } from './sso'

describe('ssoCode', () => {
  it('reads the code from the fragment of /sso only', () => {
    expect(ssoCode('/sso', '#code=abc_DEF-123')).toBe('abc_DEF-123')
    expect(ssoCode('/console/sso/', '#code=abc')).toBe('abc')
    expect(ssoCode('/', '#code=abc')).toBeNull()
    expect(ssoCode('/sso', '')).toBeNull()
    expect(ssoCode('/sso', '#code=')).toBeNull()
  })
})

describe('ssoErrorText', () => {
  it('names each refusal', () => {
    const text = (code: string) => ssoErrorText(new ApiError(400, 'x', code))
    expect(text('sso_code_invalid')).toMatch(/expired/)
    expect(text('sso_unavailable')).toMatch(/order-checker/i)
    expect(text('sso_not_configured')).toMatch(/not set up/)
    expect(ssoErrorText(new Error('net'))).toMatch(/didn't work/)
  })
})
