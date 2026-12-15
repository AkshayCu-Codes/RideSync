import { useState } from 'react'
import {
  ApiError,
  createRide,
  joinRide,
  leaveRide,
  type JoinedParticipant,
  type Ride,
} from '../api/rides'

type RideSessionState = {
  ride?: Ride
  participant?: JoinedParticipant
  error?: string
  isCreating: boolean
  isJoining: boolean
  isLeaving: boolean
}

const PARTICIPANT_STORAGE_KEY = 'ridesync.participant'

/** Restores the joined ride so a reload, or reopening the app from the overlay, keeps it. */
function loadStoredParticipant(): JoinedParticipant | undefined {
  try {
    const stored = localStorage.getItem(PARTICIPANT_STORAGE_KEY)
    return stored ? (JSON.parse(stored) as JoinedParticipant) : undefined
  } catch {
    return undefined
  }
}

function storeParticipant(participant: JoinedParticipant | undefined) {
  try {
    if (participant) {
      localStorage.setItem(PARTICIPANT_STORAGE_KEY, JSON.stringify(participant))
    } else {
      localStorage.removeItem(PARTICIPANT_STORAGE_KEY)
    }
  } catch {
    // Storage can be unavailable (private browsing); the session then lasts for this page only.
  }
}

function isMembershipGone(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 401 || error.status === 404)
}

export function useRideSession() {
  const [state, setState] = useState<RideSessionState>(() => ({
    participant: loadStoredParticipant(),
    isCreating: false,
    isJoining: false,
    isLeaving: false,
  }))

  async function create(name: string) {
    setState((current) => ({ ...current, error: undefined, isCreating: true }))

    try {
      const ride = await createRide(name)
      setState((current) => ({ ...current, ride, isCreating: false }))
      return ride
    } catch (error) {
      setState((current) => ({
        ...current,
        error: error instanceof Error ? error.message : 'Unable to create the ride.',
        isCreating: false,
      }))
      return undefined
    }
  }

  async function join(rideId: string, displayName: string) {
    setState((current) => ({ ...current, error: undefined, isJoining: true }))

    try {
      const participant = await joinRide(rideId, displayName)
      storeParticipant(participant)
      setState((current) => ({ ...current, participant, isJoining: false }))
      return participant
    } catch (error) {
      setState((current) => ({
        ...current,
        error: error instanceof Error ? error.message : 'Unable to join the ride.',
        isJoining: false,
      }))
      return undefined
    }
  }

  async function leave() {
    if (!state.participant) return false

    setState((current) => ({ ...current, error: undefined, isLeaving: true }))

    try {
      await leaveRide(state.participant)
      storeParticipant(undefined)
      setState((current) => ({ ...current, participant: undefined, isLeaving: false }))
      return true
    } catch (error) {
      if (isMembershipGone(error)) {
        // The server no longer knows this membership, so there is nothing left to leave.
        storeParticipant(undefined)
        setState((current) => ({ ...current, participant: undefined, isLeaving: false }))
        return true
      }

      setState((current) => ({
        ...current,
        error: error instanceof Error ? error.message : 'Unable to leave the ride.',
        isLeaving: false,
      }))
      return false
    }
  }

  return { ...state, create, join, leave }
}
