package com.ridesync.app.tracking;

import android.content.Context;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.os.Build;
import android.os.SystemClock;
import android.os.VibrationEffect;
import android.os.Vibrator;

/**
 * Signals changes in the group's state through sound and vibration, so riders learn that
 * something changed without looking at the screen. Only transitions alert, and repeated
 * warnings are rate-limited so a rider at the edge of a threshold is not buzzed continuously.
 */
final class RideAlerts {

    private static final long ALERT_COOLDOWN_MILLIS = 30_000;
    private static final long[] ATTENTION_PATTERN = {0, 250, 150, 250};
    private static final long[] RECOVERY_PATTERN = {0, 120};

    private final Vibrator vibrator;
    private ToneGenerator toneGenerator;
    private RideGroupStatus.Level previousLevel;
    private long lastAttentionAlertAtMillis = -ALERT_COOLDOWN_MILLIS;

    @SuppressWarnings("deprecation")
    RideAlerts(Context context) {
        vibrator = (Vibrator) context.getSystemService(Context.VIBRATOR_SERVICE);
        try {
            toneGenerator = new ToneGenerator(AudioManager.STREAM_NOTIFICATION, 80);
        } catch (RuntimeException unavailable) {
            toneGenerator = null;
        }
    }

    void onStatus(RideGroupStatus status) {
        RideGroupStatus.Level previous = previousLevel;
        previousLevel = status.level;
        if (previous == null || previous == status.level) return;

        if (status.level.severity > previous.severity) {
            long now = SystemClock.elapsedRealtime();
            if (now - lastAttentionAlertAtMillis < ALERT_COOLDOWN_MILLIS) return;
            lastAttentionAlertAtMillis = now;
            vibrate(ATTENTION_PATTERN);
            if (toneGenerator != null) toneGenerator.startTone(ToneGenerator.TONE_PROP_BEEP2, 300);
        } else if (status.level.severity < previous.severity) {
            vibrate(RECOVERY_PATTERN);
        }
    }

    void release() {
        if (toneGenerator != null) {
            toneGenerator.release();
            toneGenerator = null;
        }
    }

    @SuppressWarnings("deprecation")
    private void vibrate(long[] pattern) {
        if (vibrator == null || !vibrator.hasVibrator()) return;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            vibrator.vibrate(VibrationEffect.createWaveform(pattern, -1));
        } else {
            vibrator.vibrate(pattern, -1);
        }
    }
}
