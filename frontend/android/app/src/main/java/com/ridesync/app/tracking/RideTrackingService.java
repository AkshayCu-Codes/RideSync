package com.ridesync.app.tracking;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.location.Location;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.SystemClock;
import androidx.annotation.NonNull;
import androidx.core.app.NotificationCompat;
import androidx.core.app.ServiceCompat;
import androidx.core.content.ContextCompat;
import com.google.android.gms.location.FusedLocationProviderClient;
import com.google.android.gms.location.LocationCallback;
import com.google.android.gms.location.LocationRequest;
import com.google.android.gms.location.LocationResult;
import com.google.android.gms.location.LocationServices;
import com.google.android.gms.location.Priority;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Shares the rider's location while RideSync is in the background or the screen is locked.
 *
 * <p>Runs as a location foreground service started while the app is visible, so it does not
 * need the separate background-location permission. Each location report also returns the
 * group's latest locations, which drive the overlay bubble, the notification and the alerts.
 */
public class RideTrackingService extends Service {

    /** Receives updates for the web layer; always called on the main thread. */
    public interface Listener {
        void onRideUpdate(Snapshot snapshot);

        void onTrackingStopped(String reason);
    }

    public static final class Snapshot {
        public final JSONArray locations;
        public final Double latitude;
        public final Double longitude;
        public final RideGroupStatus status;

        Snapshot(JSONArray locations, Double latitude, Double longitude, RideGroupStatus status) {
            this.locations = locations;
            this.latitude = latitude;
            this.longitude = longitude;
            this.status = status;
        }
    }

    public static final String STOP_REASON_USER = "stopped_by_user";
    public static final String STOP_REASON_ACCESS_REVOKED = "access_revoked";
    public static final String STOP_REASON_PERMISSION = "location_permission_missing";

    static final String ACTION_STOP = "com.ridesync.app.tracking.STOP";
    private static final String CHANNEL_ID = "ride_tracking";
    private static final int NOTIFICATION_ID = 4101;
    private static final long LOCATION_INTERVAL_MILLIS = 3_000;
    private static final long STATUS_TICK_MILLIS = 5_000;
    private static final long STALE_AFTER_MILLIS = 60_000;
    private static final long OFFLINE_AFTER_MILLIS = 30_000;

    private static volatile Listener listener;
    private static volatile boolean appInForeground = true;
    private static volatile RideTrackingService instance;

    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final ExecutorService network = Executors.newSingleThreadExecutor();
    private final AtomicBoolean reportInFlight = new AtomicBoolean(false);
    private final Map<String, RideGroupStatus.RiderPosition> riders = new HashMap<>();
    private final Map<String, String> riderUpdatedAt = new HashMap<>();

    private RideTrackingConfig config;
    private RideApiClient apiClient;
    private FusedLocationProviderClient locationClient;
    private RideOverlayBubble overlay;
    private RideAlerts alerts;
    private boolean receivingLocations;
    private Double latitude;
    private Double longitude;
    private JSONArray lastLocations = new JSONArray();
    private long trackingStartedAtMillis;
    private long lastSyncAtMillis;
    private RideGroupStatus status;

    private final LocationCallback locationCallback = new LocationCallback() {
        @Override
        public void onLocationResult(@NonNull LocationResult result) {
            Location location = result.getLastLocation();
            if (location != null) onLocation(location);
        }
    };

    private final Runnable statusTick = new Runnable() {
        @Override
        public void run() {
            publishStatus();
            mainHandler.postDelayed(this, STATUS_TICK_MILLIS);
        }
    };

    public static void setListener(Listener newListener) {
        listener = newListener;
    }

    public static void clearListener(Listener oldListener) {
        if (listener == oldListener) listener = null;
    }

    /** The overlay is only shown while RideSync itself is not on screen. */
    public static void setAppInForeground(boolean inForeground) {
        appInForeground = inForeground;
        RideTrackingService service = instance;
        if (service != null) service.mainHandler.post(service::refreshOverlay);
    }

    public static void start(Context context, String apiBaseUrl, String rideId, String participantId, String accessToken) {
        Intent intent = new Intent(context, RideTrackingService.class);
        new RideTrackingConfig(apiBaseUrl, rideId, participantId, accessToken).writeTo(intent);
        ContextCompat.startForegroundService(context, intent);
    }

    public static void stop(Context context) {
        context.stopService(new Intent(context, RideTrackingService.class));
    }

    @Override
    public void onCreate() {
        super.onCreate();
        instance = this;
        locationClient = LocationServices.getFusedLocationProviderClient(this);
        overlay = new RideOverlayBubble(this);
        alerts = new RideAlerts(this);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACTION_STOP.equals(intent.getAction())) {
            stopTracking(STOP_REASON_USER);
            return START_NOT_STICKY;
        }

        RideTrackingConfig nextConfig = RideTrackingConfig.fromIntent(intent);
        if (nextConfig == null) {
            stopSelf();
            return START_NOT_STICKY;
        }

        if (!nextConfig.isSameParticipant(config)) resetRide();
        config = nextConfig;
        apiClient = new RideApiClient(nextConfig);

        try {
            ServiceCompat.startForeground(
                this,
                NOTIFICATION_ID,
                buildNotification(status == null ? "Starting location sharing…" : status.summary()),
                Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q
                    ? ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
                    : 0
            );
        } catch (RuntimeException notAllowed) {
            // Thrown when location permission is missing or the app was not in the foreground.
            stopTracking(STOP_REASON_PERMISSION);
            return START_NOT_STICKY;
        }

        startLocationUpdates();
        // Redeliver the intent so the ride credentials survive the system restarting the service.
        return START_REDELIVER_INTENT;
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onDestroy() {
        releaseResources();
        alerts.release();
        network.shutdownNow();
        if (instance == this) instance = null;
        super.onDestroy();
    }

    private void resetRide() {
        riders.clear();
        riderUpdatedAt.clear();
        lastLocations = new JSONArray();
        status = null;
        trackingStartedAtMillis = SystemClock.elapsedRealtime();
        lastSyncAtMillis = 0;
    }

    private void startLocationUpdates() {
        if (receivingLocations) return;
        LocationRequest request = new LocationRequest.Builder(Priority.PRIORITY_HIGH_ACCURACY, LOCATION_INTERVAL_MILLIS)
            .setMinUpdateIntervalMillis(LOCATION_INTERVAL_MILLIS / 2)
            .build();
        try {
            locationClient.requestLocationUpdates(request, locationCallback, Looper.getMainLooper());
            receivingLocations = true;
        } catch (SecurityException permissionRevoked) {
            stopTracking(STOP_REASON_PERMISSION);
            return;
        }
        mainHandler.removeCallbacks(statusTick);
        mainHandler.post(statusTick);
    }

    private void onLocation(Location location) {
        latitude = location.getLatitude();
        longitude = location.getLongitude();
        Float accuracy = location.hasAccuracy() ? location.getAccuracy() : null;
        report(location.getLatitude(), location.getLongitude(), accuracy);
    }

    private void report(double reportLatitude, double reportLongitude, Float accuracy) {
        RideApiClient client = apiClient;
        if (client == null || !reportInFlight.compareAndSet(false, true)) return;

        network.execute(() -> {
            RideApiClient.Response response = null;
            try {
                response = client.reportLocation(reportLatitude, reportLongitude, accuracy);
            } catch (Exception networkError) {
                // Treated as a missed sync; the status falls back to offline after a grace period.
            } finally {
                reportInFlight.set(false);
            }
            RideApiClient.Response result = response;
            mainHandler.post(() -> onReportResult(client, result));
        });
    }

    private void onReportResult(RideApiClient client, RideApiClient.Response response) {
        if (client != apiClient || response == null) return;
        if (response.isAccessRevoked()) {
            stopTracking(STOP_REASON_ACCESS_REVOKED);
            return;
        }
        if (!response.isSuccessful()) return;

        lastSyncAtMillis = SystemClock.elapsedRealtime();
        lastLocations = response.locations;
        updateRiders(response.locations);
        publishStatus();
    }

    /** Tracks when each rider's location last changed, so silent riders can be flagged. */
    private void updateRiders(JSONArray locations) {
        long now = SystemClock.elapsedRealtime();
        Set<String> present = new HashSet<>();
        for (int index = 0; index < locations.length(); index++) {
            JSONObject location = locations.optJSONObject(index);
            if (location == null) continue;
            String participantId = location.optString("participant_id");
            String updatedAt = location.optString("updated_at");
            present.add(participantId);

            RideGroupStatus.RiderPosition previous = riders.get(participantId);
            boolean changed = previous == null || !updatedAt.equals(riderUpdatedAt.get(participantId));
            riders.put(
                participantId,
                new RideGroupStatus.RiderPosition(
                    location.optDouble("latitude"),
                    location.optDouble("longitude"),
                    changed ? now : previous.lastSeenMillis
                )
            );
            riderUpdatedAt.put(participantId, updatedAt);
        }
        riders.keySet().retainAll(present);
        riderUpdatedAt.keySet().retainAll(present);
    }

    private void publishStatus() {
        if (config == null) return;
        long now = SystemClock.elapsedRealtime();
        long lastContact = lastSyncAtMillis == 0 ? trackingStartedAtMillis : lastSyncAtMillis;

        status = now - lastContact > OFFLINE_AFTER_MILLIS
            ? RideGroupStatus.offline(riders.size() + 1)
            : RideGroupStatus.evaluate(latitude, longitude, riders.values(), now, STALE_AFTER_MILLIS);

        alerts.onStatus(status);
        updateNotification(status.summary());
        refreshOverlay();

        Listener current = listener;
        if (current != null) current.onRideUpdate(new Snapshot(lastLocations, latitude, longitude, status));
    }

    private void refreshOverlay() {
        if (overlay == null) return;
        if (appInForeground || status == null || config == null) {
            overlay.hide();
        } else {
            overlay.show(status);
        }
    }

    private void stopTracking(String reason) {
        releaseResources();
        ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE);
        stopSelf();
        Listener current = listener;
        if (current != null) current.onTrackingStopped(reason);
    }

    private void releaseResources() {
        mainHandler.removeCallbacks(statusTick);
        if (receivingLocations) {
            locationClient.removeLocationUpdates(locationCallback);
            receivingLocations = false;
        }
        if (overlay != null) overlay.hide();
        config = null;
        apiClient = null;
    }

    private Notification buildNotification(String text) {
        createNotificationChannel();

        Intent launch = getPackageManager().getLaunchIntentForPackage(getPackageName());
        PendingIntent openApp = launch == null
            ? null
            : PendingIntent.getActivity(this, 0, launch, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        PendingIntent stopSharing = PendingIntent.getService(
            this,
            1,
            new Intent(this, RideTrackingService.class).setAction(ACTION_STOP),
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT
        );

        return new NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_menu_mylocation)
            .setContentTitle("RideSync is sharing your location")
            .setContentText(text)
            .setContentIntent(openApp)
            .addAction(0, "Stop sharing", stopSharing)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setSilent(true)
            .setCategory(NotificationCompat.CATEGORY_NAVIGATION)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .build();
    }

    private void updateNotification(String text) {
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (manager != null) manager.notify(NOTIFICATION_ID, buildNotification(text));
    }

    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (manager == null || manager.getNotificationChannel(CHANNEL_ID) != null) return;
        NotificationChannel channel = new NotificationChannel(
            CHANNEL_ID,
            "Ride location sharing",
            NotificationManager.IMPORTANCE_LOW
        );
        channel.setDescription("Shown while RideSync shares your location with your ride.");
        manager.createNotificationChannel(channel);
    }
}
