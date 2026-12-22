import { describe, expect, it } from 'vitest'
import { ApiError } from '../api/http'
import { errorText } from './errors'

describe('errorText', () => {
  it("shows the API's detail, not the status prefix", () => {
    expect(errorText(new ApiError(401, 'wrong username or password', 'wrong_credentials'))).toBe('wrong username or password')
  })
  it('falls back to the message', () => {
    expect(errorText(new Error('offline'))).toBe('offline')
    expect(errorText('x')).toBe('x')
  })
})
