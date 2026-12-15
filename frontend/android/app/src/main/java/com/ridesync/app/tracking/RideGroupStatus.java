package com.ridesync.app.tracking;

import java.util.Collection;
import java.util.Locale;

/**
 * A glanceable summary of where the rest of the group is, shown in the overlay bubble and the
 * tracking notification. It deliberately reduces the ride to one colour and one number so a
 * rider never needs to read the screen for more than a moment.
 */
public final class RideGroupStatus {

    public enum Level {
        /** No other riders are sharing yet, or this device has no location fix. */
        WAITING(0),
        /** Every rider is within {@link #SPREAD_DISTANCE_METERS}. */
        TOGETHER(0),
        /** At least one rider is further away than {@link #SPREAD_DISTANCE_METERS}. */
        SPREAD(1),
        /** At least one rider has stopped reporting their location. */
        ATTENTION(2),
        /** This device cannot reach the RideSync server. */
        OFFLINE(2);

        /** Higher values need more of the rider's attention; used to decide when to alert. */
        public final int severity;

        Level(int severity) {
            this.severity = severity;
        }
    }

    public static final double SPREAD_DISTANCE_METERS = 2_000;
    private static final double EARTH_RADIUS_METERS = 6_371_000;

    public final Level level;
    /** Riders in the ride including this device. */
    public final int riderCount;
    /** Distance to the furthest rider still reporting, or -1 when it is unknown. */
    public final double furthestDistanceMeters;
    /** Riders whose location has not changed within the stale window. */
    public final int staleCount;

    private RideGroupStatus(Level level, int riderCount, double furthestDistanceMeters, int staleCount) {
        this.level = level;
        this.riderCount = riderCount;
        this.furthestDistanceMeters = furthestDistanceMeters;
        this.staleCount = staleCount;
    }

    /** A rider's last known position and when this device last saw it change. */
    public static final class RiderPosition {
        public final double latitude;
        public final double longitude;
        public final long lastSeenMillis;

        public RiderPosition(double latitude, double longitude, long lastSeenMillis) {
            this.latitude = latitude;
            this.longitude = longitude;
            this.lastSeenMillis = lastSeenMillis;
        }
    }

    public static RideGroupStatus evaluate(
        Double selfLatitude,
        Double selfLongitude,
        Collection<RiderPosition> others,
        long nowMillis,
        long staleAfterMillis
    ) {
        int riderCount = others.size() + 1;
        int staleCount = 0;
        double furthest = -1;
        boolean hasSelf = selfLatitude != null && selfLongitude != null;

        for (RiderPosition other : others) {
            if (nowMillis - other.lastSeenMillis > staleAfterMillis) {
                staleCount++;
            } else if (hasSelf) {
                furthest = Math.max(
                    furthest,
                    distanceMeters(selfLatitude, selfLongitude, other.latitude, other.longitude)
                );
            }
        }

        Level level;
        if (others.isEmpty()) {
            level = Level.WAITING;
        } else if (staleCount > 0) {
            level = Level.ATTENTION;
        } else if (!hasSelf) {
            level = Level.WAITING;
        } else if (furthest > SPREAD_DISTANCE_METERS) {
            level = Level.SPREAD;
        } else {
            level = Level.TOGETHER;
        }
        return new RideGroupStatus(level, riderCount, furthest, staleCount);
    }

    public static RideGroupStatus offline(int riderCount) {
        return new RideGroupStatus(Level.OFFLINE, riderCount, -1, 0);
    }

    /** The single large value shown in the bubble. */
    public String primaryText() {
        if (level == Level.OFFLINE) return "!";
        if (furthestDistanceMeters < 0) return "–";
        return formatDistance(furthestDistanceMeters);
    }

    /** The small caption under the primary value. */
    public String secondaryText() {
        switch (level) {
            case OFFLINE:
                return "offline";
            case ATTENTION:
                return staleCount + " no signal";
            case WAITING:
                return riderCount > 1 ? riderCount + " riders" : "waiting";
            default:
                return riderCount + " riders";
        }
    }

    /** A sentence for the notification and for screen readers. */
    public String summary() {
        switch (level) {
            case OFFLINE:
                return "Can't reach RideSync — check your connection";
            case ATTENTION:
                return staleCount == 1
                    ? "1 rider has lost signal"
                    : staleCount + " riders have lost signal";
            case SPREAD:
                return "Group is spread out — furthest rider " + primaryText() + " away";
            case TOGETHER:
                return "Group together — furthest rider " + primaryText() + " away";
            default:
                return riderCount > 1 ? "Waiting for locations" : "Waiting for other riders to join";
        }
    }

    static String formatDistance(double meters) {
        if (meters < 1_000) {
            return Math.round(meters / 10) * 10 + " m";
        }
        return String.format(Locale.ROOT, "%.1f km", meters / 1_000);
    }

    static double distanceMeters(double lat1, double lng1, double lat2, double lng2) {
        double dLat = Math.toRadians(lat2 - lat1);
        double dLng = Math.toRadians(lng2 - lng1);
        double a = Math.sin(dLat / 2) * Math.sin(dLat / 2)
            + Math.cos(Math.toRadians(lat1)) * Math.cos(Math.toRadians(lat2))
            * Math.sin(dLng / 2) * Math.sin(dLng / 2);
        return 2 * EARTH_RADIUS_METERS * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }
}
