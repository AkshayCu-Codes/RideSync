export type ParticipantLocation = {
  participantId: string
  latitude: number
  longitude: number
  accuracy?: number
  updatedAt: string
}

/** A participant location as sent by the RideSync API. */
export type ParticipantLocationPayload = {
  participant_id: string
  latitude: number
  longitude: number
  accuracy?: number | null
  updated_at: string
}

export function toParticipantLocation(payload: ParticipantLocationPayload): ParticipantLocation {
  return {
    participantId: payload.participant_id,
    latitude: payload.latitude,
    longitude: payload.longitude,
    accuracy: payload.accuracy ?? undefined,
    updatedAt: payload.updated_at,
  }
}
