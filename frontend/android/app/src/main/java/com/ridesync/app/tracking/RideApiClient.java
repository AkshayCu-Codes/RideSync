package com.ridesync.app.tracking;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Reports this rider's location and receives the rest of the group's in the same request. */
final class RideApiClient {

    private static final int TIMEOUT_MILLIS = 10_000;

    static final class Response {
        final int statusCode;
        /** The other riders' latest locations; null unless the request succeeded. */
        final JSONArray locations;

        Response(int statusCode, JSONArray locations) {
            this.statusCode = statusCode;
            this.locations = locations;
        }

        boolean isSuccessful() {
            return statusCode == HttpURLConnection.HTTP_OK && locations != null;
        }

        /** The ride or participant no longer exists, or the token was revoked. */
        boolean isAccessRevoked() {
            return statusCode == HttpURLConnection.HTTP_UNAUTHORIZED
                || statusCode == HttpURLConnection.HTTP_NOT_FOUND;
        }
    }

    private final RideTrackingConfig config;

    RideApiClient(RideTrackingConfig config) {
        this.config = config;
    }

    Response reportLocation(double latitude, double longitude, Float accuracy)
        throws IOException, JSONException {
        URL url = new URL(
            config.apiBaseUrl
                + "/api/v1/rides/" + config.rideId
                + "/participants/" + config.participantId
                + "/locations"
        );
        JSONObject body = new JSONObject();
        body.put("latitude", latitude);
        body.put("longitude", longitude);
        if (accuracy != null) body.put("accuracy", accuracy.doubleValue());

        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        try {
            connection.setRequestMethod("POST");
            connection.setConnectTimeout(TIMEOUT_MILLIS);
            connection.setReadTimeout(TIMEOUT_MILLIS);
            connection.setDoOutput(true);
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("Content-Type", "application/json");
            connection.setRequestProperty("Authorization", "Bearer " + config.accessToken);

            try (OutputStream output = connection.getOutputStream()) {
                output.write(body.toString().getBytes(StandardCharsets.UTF_8));
            }

            int statusCode = connection.getResponseCode();
            if (statusCode != HttpURLConnection.HTTP_OK) {
                return new Response(statusCode, null);
            }
            try (InputStream input = connection.getInputStream()) {
                JSONObject snapshot = new JSONObject(readAll(input));
                return new Response(statusCode, snapshot.getJSONArray("locations"));
            }
        } finally {
            connection.disconnect();
        }
    }

    private static String readAll(InputStream input) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        byte[] chunk = new byte[4096];
        int read;
        while ((read = input.read(chunk)) != -1) {
            buffer.write(chunk, 0, read);
        }
        return buffer.toString("UTF-8");
    }
}
