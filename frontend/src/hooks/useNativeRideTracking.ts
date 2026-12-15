import { useEffect, useState } from 'react'
import type { JoinedParticipant } from '../api/rides'
import { environment } from '../config/environment'
import { toParticipantLocation } from '../location/types'
import { RideTracking, type TrackingStoppedReason } from '../native/rideTracking'
import type { LocationSharingState } from './useRideLocationSharing'

const stoppedMessages: Record<TrackingStoppedReason, string> = {
  stopped_by_user: 'Location sharing was stopped from the notification.',
  access_revoked: 'Your ride access is no longer valid. Rejoin the ride to share your location.',
  location_permission_missing: 'Location sharing stopped because location permission was removed.',
}

/**
 * Shares the participant's location through the native background service, which keeps
 * running while another app (such as Google Maps) is open or the phone is locked.
 */
export function useNativeRideTracking(participant?: JoinedParticipant): LocationSharingState {
  const [state, setState] = useState<LocationSharingState>({ locations: [], status: 'idle' })

  useEffect(() => {
    if (!participant) {
      setState({ locations: [], status: 'idle' })
      return
    }
    const activeParticipant = participant
    let active = true

    const listeners = [
      RideTracking.addListener('rideUpdate', (update) => {
        if (!active) return
        setState({
          currentLocation: update.currentLocation,
          groupStatus: update.status,
          locations: update.locations.map(toParticipantLocation),
          status: 'connected',
        })
      }),
      RideTracking.addListener('trackingStopped', ({ reason }) => {
        if (!active) return
        setState({ error: stoppedMessages[reason], locations: [], status: 'idle' })
      }),
    ]

    async function startTracking() {
      setState({ locations: [], status: 'connecting' })
      const permissions = await RideTracking.requestPermissions({
        permissions: ['location', 'notifications'],
      })
      if (permissions.location !== 'granted') {
        throw new Error('RideSync needs precise location access to share your position.')
      }
      await RideTracking.start({
        apiBaseUrl: environment.apiBaseUrl,
        rideId: activeParticipant.ride_id,
        participantId: activeParticipant.id,
        accessToken: activeParticipant.access_token,
      })
    }

    startTracking().catch((error: unknown) => {
      if (!active) return
      setState({
        error: error instanceof Error ? error.message : 'Unable to start location sharing.',
        locations: [],
        status: 'idle',
      })
    })

    return () => {
      active = false
      listeners.forEach((listener) => listener.then((handle) => handle.remove()))
      void RideTracking.stop()
    }
  }, [participant?.id, participant?.ride_id, participant?.access_token])

  return state
}
