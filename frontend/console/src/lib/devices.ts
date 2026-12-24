// The Devices page's list (as order-checker's revoked devices): disabled phones are hidden
// unless asked for, and counted for the toggle.
import type { Device } from '../types'

export function shownDevices(devices: Device[], showDisabled: boolean): { rows: Device[]; disabled: number } {
  const disabled = devices.filter((d) => !d.active).length
  return { rows: showDisabled ? devices : devices.filter((d) => d.active), disabled }
}
