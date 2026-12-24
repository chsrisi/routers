import { describe, expect, it } from 'vitest'
import type { Device } from '../types'
import { shownDevices } from './devices'

const device = (id: number, active: boolean) => ({ id, name: `Phone ${id}`, active }) as Device

describe('Devices list', () => {
  const list = [device(1, true), device(2, false), device(3, true)]

  it('hides disabled phones and counts them for the toggle', () => {
    expect(shownDevices(list, false)).toEqual({ rows: [list[0], list[2]], disabled: 1 })
  })

  it('shows them when asked', () => {
    expect(shownDevices(list, true).rows.map((d) => d.id)).toEqual([1, 2, 3])
  })
})
