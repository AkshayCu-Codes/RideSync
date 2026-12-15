package com.ridesync.app;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;
import com.ridesync.app.tracking.RideTrackingPlugin;

public class MainActivity extends BridgeActivity {

    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(RideTrackingPlugin.class);
        super.onCreate(savedInstanceState);
    }
}
