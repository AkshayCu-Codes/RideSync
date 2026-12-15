import type { JoinedParticipant } from '../api/rides'
import { isNativeApp } from '../native/rideTracking'
import { useNativeRideTracking } from './useNativeRideTracking'
import { type LocationSharingState, useRideLocationSharing } from './useRideLocationSharing'

/**
 * Shares the rider's live location using the best transport for the platform: the native
 * background service in the Android app, or a WebSocket while the browser tab is open.
 */
export function useLiveLocations(participant?: JoinedParticipant): LocationSharingState {
  const web = useRideLocationSharing(isNativeApp ? undefined : participant)
  const native = useNativeRideTracking(isNativeApp ? participant : undefined)
  return isNativeApp ? native : web
}
