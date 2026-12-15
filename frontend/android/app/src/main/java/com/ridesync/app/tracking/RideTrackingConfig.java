package com.ridesync.app.tracking;

import android.content.Intent;

/** The ride credentials the tracking service needs, carried in its start intent. */
final class RideTrackingConfig {

    static final String EXTRA_API_BASE_URL = "com.ridesync.app.tracking.API_BASE_URL";
    static final String EXTRA_RIDE_ID = "com.ridesync.app.tracking.RIDE_ID";
    static final String EXTRA_PARTICIPANT_ID = "com.ridesync.app.tracking.PARTICIPANT_ID";
    static final String EXTRA_ACCESS_TOKEN = "com.ridesync.app.tracking.ACCESS_TOKEN";

    final String apiBaseUrl;
    final String rideId;
    final String participantId;
    final String accessToken;

    RideTrackingConfig(String apiBaseUrl, String rideId, String participantId, String accessToken) {
        this.apiBaseUrl = apiBaseUrl.replaceAll("/+$", "");
        this.rideId = rideId;
        this.participantId = participantId;
        this.accessToken = accessToken;
    }

    void writeTo(Intent intent) {
        intent.putExtra(EXTRA_API_BASE_URL, apiBaseUrl);
        intent.putExtra(EXTRA_RIDE_ID, rideId);
        intent.putExtra(EXTRA_PARTICIPANT_ID, participantId);
        intent.putExtra(EXTRA_ACCESS_TOKEN, accessToken);
    }

    /** Returns null when the intent is missing any required value. */
    static RideTrackingConfig fromIntent(Intent intent) {
        if (intent == null) return null;
        String apiBaseUrl = intent.getStringExtra(EXTRA_API_BASE_URL);
        String rideId = intent.getStringExtra(EXTRA_RIDE_ID);
        String participantId = intent.getStringExtra(EXTRA_PARTICIPANT_ID);
        String accessToken = intent.getStringExtra(EXTRA_ACCESS_TOKEN);
        if (isBlank(apiBaseUrl) || isBlank(rideId) || isBlank(participantId) || isBlank(accessToken)) {
            return null;
        }
        return new RideTrackingConfig(apiBaseUrl, rideId, participantId, accessToken);
    }

    boolean isSameParticipant(RideTrackingConfig other) {
        return other != null
            && rideId.equals(other.rideId)
            && participantId.equals(other.participantId);
    }

    private static boolean isBlank(String value) {
        return value == null || value.trim().isEmpty();
    }
}
