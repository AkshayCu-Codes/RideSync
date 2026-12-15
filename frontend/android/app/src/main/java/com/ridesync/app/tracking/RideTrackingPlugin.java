package com.ridesync.app.tracking;

import android.Manifest;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import java.util.Locale;

/**
 * Exposes native ride tracking to the web layer as the {@code RideTracking} Capacitor plugin.
 *
 * <p>Permission aliases: {@code location} is required to start tracking; {@code notifications}
 * (Android 13+) is optional and only controls whether the ongoing notification is visible.
 */
@CapacitorPlugin(
    name = "RideTracking",
    permissions = {
        @Permission(
            alias = "location",
            strings = { Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_FINE_LOCATION }
        ),
        @Permission(alias = "notifications", strings = { Manifest.permission.POST_NOTIFICATIONS })
    }
)
public class RideTrackingPlugin extends Plugin implements RideTrackingService.Listener {

    @Override
    public void load() {
        RideTrackingService.setListener(this);
    }

    @Override
    protected void handleOnResume() {
        RideTrackingService.setAppInForeground(true);
    }

    @Override
    protected void handleOnPause() {
        RideTrackingService.setAppInForeground(false);
    }

    @Override
    protected void handleOnDestroy() {
        RideTrackingService.clearListener(this);
    }

    @PluginMethod
    public void start(PluginCall call) {
        String apiBaseUrl = call.getString("apiBaseUrl");
        String rideId = call.getString("rideId");
        String participantId = call.getString("participantId");
        String accessToken = call.getString("accessToken");
        if (isBlank(apiBaseUrl) || isBlank(rideId) || isBlank(participantId) || isBlank(accessToken)) {
            call.reject("apiBaseUrl, rideId, participantId and accessToken are required.");
            return;
        }
        if (getPermissionState("location") != PermissionState.GRANTED) {
            call.reject("Location permission is required to share your location.", "LOCATION_PERMISSION_REQUIRED");
            return;
        }

        try {
            RideTrackingService.start(getContext(), apiBaseUrl, rideId, participantId, accessToken);
            call.resolve();
        } catch (RuntimeException error) {
            call.reject("RideSync could not start location sharing.", error);
        }
    }

    @PluginMethod
    public void stop(PluginCall call) {
        RideTrackingService.stop(getContext());
        call.resolve();
    }

    @PluginMethod
    public void checkOverlayPermission(PluginCall call) {
        JSObject result = new JSObject();
        result.put("granted", RideOverlayBubble.canDrawOverlays(getContext()));
        call.resolve(result);
    }

    @PluginMethod
    public void openOverlaySettings(PluginCall call) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            Intent intent = new Intent(
                Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                Uri.parse("package:" + getContext().getPackageName())
            );
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(intent);
        }
        call.resolve();
    }

    @Override
    public void onRideUpdate(RideTrackingService.Snapshot snapshot) {
        JSObject data = new JSObject();
        data.put("locations", snapshot.locations);
        if (snapshot.latitude != null && snapshot.longitude != null) {
            JSObject currentLocation = new JSObject();
            currentLocation.put("latitude", snapshot.latitude.doubleValue());
            currentLocation.put("longitude", snapshot.longitude.doubleValue());
            data.put("currentLocation", currentLocation);
        }
        JSObject status = new JSObject();
        status.put("level", snapshot.status.level.name().toLowerCase(Locale.ROOT));
        status.put("summary", snapshot.status.summary());
        data.put("status", status);
        notifyListeners("rideUpdate", data);
    }

    @Override
    public void onTrackingStopped(String reason) {
        JSObject data = new JSObject();
        data.put("reason", reason);
        notifyListeners("trackingStopped", data);
    }

    private static boolean isBlank(String value) {
        return value == null || value.trim().isEmpty();
    }
}
