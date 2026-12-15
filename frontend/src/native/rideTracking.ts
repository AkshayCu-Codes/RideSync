import {
  Capacitor,
  registerPlugin,
  type PermissionState,
  type PluginListenerHandle,
} from '@capacitor/core'
import type { ParticipantLocationPayload } from '../location/types'

export type GroupStatusLevel = 'waiting' | 'together' | 'spread' | 'attention' | 'offline'

export type GroupStatus = {
  level: GroupStatusLevel
  summary: string
}

export type RideUpdateEvent = {
  locations: ParticipantLocationPayload[]
  currentLocation?: { latitude: number; longitude: number }
  status: GroupStatus
}

export type TrackingStoppedReason =
  | 'stopped_by_user'
  | 'access_revoked'
  | 'location_permission_missing'

type RideTrackingPermissions = {
  location: PermissionState
  notifications: PermissionState
}

type RideTrackingPermissionAlias = keyof RideTrackingPermissions

export interface RideTrackingPlugin {
  start(options: {
    apiBaseUrl: string
    rideId: string
    participantId: string
    accessToken: string
  }): Promise<void>
  stop(): Promise<void>
  checkPermissions(): Promise<RideTrackingPermissions>
  requestPermissions(options?: {
    permissions: RideTrackingPermissionAlias[]
  }): Promise<RideTrackingPermissions>
  checkOverlayPermission(): Promise<{ granted: boolean }>
  openOverlaySettings(): Promise<void>
  addListener(
    eventName: 'rideUpdate',
    listener: (event: RideUpdateEvent) => void,
  ): Promise<PluginListenerHandle>
  addListener(
    eventName: 'trackingStopped',
    listener: (event: { reason: TrackingStoppedReason }) => void,
  ): Promise<PluginListenerHandle>
}

/** Native Android ride tracking: a background location service plus an overlay bubble. */
export const RideTracking = registerPlugin<RideTrackingPlugin>('RideTracking')

export const isNativeApp = Capacitor.isNativePlatform()
