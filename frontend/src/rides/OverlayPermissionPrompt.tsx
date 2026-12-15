import { useEffect, useState } from 'react'
import { isNativeApp, RideTracking } from '../native/rideTracking'

/**
 * Asks once, before riding, for permission to draw the group-status bubble over other apps.
 * Android grants this from a system settings screen, so the state is rechecked on return.
 */
export function OverlayPermissionPrompt() {
  const [granted, setGranted] = useState<boolean>()

  useEffect(() => {
    if (!isNativeApp) return

    function checkPermission() {
      RideTracking.checkOverlayPermission()
        .then((result) => setGranted(result.granted))
        .catch(() => setGranted(undefined))
    }

    function handleVisibilityChange() {
      if (document.visibilityState === 'visible') checkPermission()
    }

    checkPermission()
    document.addEventListener('visibilitychange', handleVisibilityChange)
    return () => document.removeEventListener('visibilitychange', handleVisibilityChange)
  }, [])

  if (!isNativeApp || granted !== false) return null

  return (
    <div className="overlay-prompt">
      <p>
        <strong>See your group over Google Maps.</strong> Allow RideSync to show a small status
        bubble on top of other apps while you navigate.
      </p>
      <button onClick={() => void RideTracking.openOverlaySettings()} type="button">
        Allow status bubble
      </button>
    </div>
  )
}
