package com.ridesync.app.tracking;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import com.ridesync.app.tracking.RideGroupStatus.Level;
import com.ridesync.app.tracking.RideGroupStatus.RiderPosition;
import java.util.Arrays;
import java.util.Collections;
import org.junit.Test;

public class RideGroupStatusTest {

    private static final long NOW = 1_000_000;
    private static final long STALE_AFTER = 60_000;
    // O'Connell Bridge, Dublin, and points roughly 500 m and 5 km away.
    private static final double LAT = 53.3473;
    private static final double LNG = -6.2591;

    @Test
    public void waitsWhenNobodyElseHasJoined() {
        RideGroupStatus status = RideGroupStatus.evaluate(LAT, LNG, Collections.emptyList(), NOW, STALE_AFTER);

        assertEquals(Level.WAITING, status.level);
        assertEquals("waiting", status.secondaryText());
    }

    @Test
    public void reportsTogetherWhenEveryoneIsClose() {
        RideGroupStatus status = RideGroupStatus.evaluate(
            LAT, LNG, Collections.singletonList(fresh(53.3518, -6.2591)), NOW, STALE_AFTER
        );

        assertEquals(Level.TOGETHER, status.level);
        assertEquals(2, status.riderCount);
        assertEquals("500 m", status.primaryText());
    }

    @Test
    public void reportsSpreadWhenSomeoneIsFarAway() {
        RideGroupStatus status = RideGroupStatus.evaluate(
            LAT, LNG, Arrays.asList(fresh(53.3518, -6.2591), fresh(53.3923, -6.2591)), NOW, STALE_AFTER
        );

        assertEquals(Level.SPREAD, status.level);
        assertEquals("5.0 km", status.primaryText());
        assertEquals("3 riders", status.secondaryText());
    }

    @Test
    public void lostSignalOutranksDistance() {
        RiderPosition stale = new RiderPosition(53.3923, -6.2591, NOW - STALE_AFTER - 1);
        RideGroupStatus status = RideGroupStatus.evaluate(
            LAT, LNG, Arrays.asList(fresh(53.3518, -6.2591), stale), NOW, STALE_AFTER
        );

        assertEquals(Level.ATTENTION, status.level);
        assertEquals(1, status.staleCount);
        assertEquals("1 no signal", status.secondaryText());
        assertEquals("500 m", status.primaryText());
    }

    @Test
    public void waitsForOwnLocationFix() {
        RideGroupStatus status = RideGroupStatus.evaluate(
            null, null, Collections.singletonList(fresh(53.3518, -6.2591)), NOW, STALE_AFTER
        );

        assertEquals(Level.WAITING, status.level);
        assertEquals("–", status.primaryText());
    }

    @Test
    public void offlineNeedsAttention() {
        RideGroupStatus status = RideGroupStatus.offline(3);

        assertEquals(Level.OFFLINE, status.level);
        assertTrue(status.level.severity > Level.TOGETHER.severity);
    }

    @Test
    public void formatsDistancesForAGlance() {
        assertEquals("0 m", RideGroupStatus.formatDistance(4));
        assertEquals("990 m", RideGroupStatus.formatDistance(987));
        assertEquals("1.2 km", RideGroupStatus.formatDistance(1_234));
    }

    @Test
    public void computesGreatCircleDistance() {
        double meters = RideGroupStatus.distanceMeters(LAT, LNG, 53.3518, -6.2591);

        assertEquals(500, meters, 5);
    }

    private static RiderPosition fresh(double latitude, double longitude) {
        return new RiderPosition(latitude, longitude, NOW);
    }
}
