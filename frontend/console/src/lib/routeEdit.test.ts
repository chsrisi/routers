import { describe, expect, it } from 'vitest'
import type { RouteStop } from '../types'
import { distance, duration, moveStop, stopAt, stopBody } from './routeEdit'

const s = (name: string): RouteStop => stopAt(-6.2, 106.8, name)

describe('moveStop', () => {
  const list = [s('a'), s('b'), s('c')]
  const names = (l: RouteStop[]) => l.map((x) => x.name).join('')

  it('moves up and down without touching the original', () => {
    expect(names(moveStop(list, 2, -1))).toBe('acb')
    expect(names(moveStop(list, 0, 1))).toBe('bac')
    expect(names(list)).toBe('abc')
  })

  it('clamps at both ends', () => {
    expect(names(moveStop(list, 0, -1))).toBe('abc')
    expect(names(moveStop(list, 2, 1))).toBe('abc')
  })

  it('ignores an index outside the list', () => {
    expect(moveStop(list, 5, 1)).toBe(list)
  })
})

describe('stops', () => {
  it('rounds a clicked position to 6 decimals', () => {
    expect(stopAt(-6.123456789, 106.987654321, 'x')).toEqual({ place_id: null, name: 'x', lat: -6.123457, lng: 106.987654, radius_m: 80 })
  })

  it('sends only what the API takes', () => {
    expect(stopBody({ ...s('a'), id: 4, seq: 1, external_id: null })).toEqual({ place_id: null, name: 'a', lat: -6.2, lng: 106.8, radius_m: 80 })
  })
})

describe('formatting', () => {
  it('distance in metres, then kilometres', () => {
    expect(distance(0)).toBe('0 m')
    expect(distance(846)).toBe('850 m')
    expect(distance(12_440)).toBe('12.4 km')
  })

  it('duration in seconds, minutes, hours', () => {
    expect(duration(45)).toBe('45 s')
    expect(duration(720)).toBe('12 min')
    expect(duration(3900)).toBe('1 h 05 min')
  })
})
