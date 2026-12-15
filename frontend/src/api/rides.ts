import { environment } from '../config/environment'

export type Ride = {
  id: string
  name: string
  created_at: string
}

export type Participant = {
  id: string
  ride_id: string
  display_name: string
  joined_at: string
}

export type JoinedParticipant = Participant & {
  access_token: string
}

export type LeaveRideResult = {
  participant_id: string
  ride_id: string
  status: 'left'
}

type ApiErrorResponse = {
  detail?: string
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

type RequestOptions = {
  body?: object
  accessToken?: string
}

async function request<T>(
  path: string,
  method: 'POST' | 'DELETE',
  { body, accessToken }: RequestOptions = {},
): Promise<T> {
  const headers: Record<string, string> = {}
  if (body) headers['Content-Type'] = 'application/json'
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`

  const response = await fetch(`${environment.apiBaseUrl}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })

  if (!response.ok) {
    const error = (await response.json().catch(() => ({}))) as ApiErrorResponse
    throw new ApiError(error.detail ?? 'RideSync could not complete that request.', response.status)
  }

  return (await response.json()) as T
}

export function createRide(name: string): Promise<Ride> {
  return request<Ride>('/api/v1/rides', 'POST', { body: { name } })
}

export function joinRide(rideId: string, displayName: string): Promise<JoinedParticipant> {
  return request<JoinedParticipant>(`/api/v1/rides/${rideId}/participants`, 'POST', {
    body: { display_name: displayName },
  })
}

export function leaveRide(participant: JoinedParticipant): Promise<LeaveRideResult> {
  return request<LeaveRideResult>(
    `/api/v1/rides/${participant.ride_id}/participants/${participant.id}`,
    'DELETE',
    { accessToken: participant.access_token },
  )
}
