package com.wafflesome.attendance;

import android.Manifest;
import android.annotation.SuppressLint;
import android.content.Context;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.location.LocationRequest;
import android.os.Build;
import android.os.Bundle;
import android.os.Looper;
import android.os.SystemClock;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;

/**
 * Location readings straight from Android, because the web view does not say when a fake GPS app
 * supplied them. Sends "reading" events until stop(). Never logs a location.
 */
@CapacitorPlugin(
    name = "DeviceLocation",
    permissions = {
        @Permission(
            alias = "location",
            strings = { Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION }
        ),
        @Permission(alias = "coarse", strings = { Manifest.permission.ACCESS_COARSE_LOCATION })
    }
)
public class DeviceLocationPlugin extends Plugin {

    private static final long OLDEST_READING_NS = 10_000_000_000L;

    /** False once stopped, so a late answer to the permission question starts nothing. */
    private boolean wanted = false;

    private final LocationListener listener = new LocationListener() {
        @Override
        public void onLocationChanged(Location location) {
            // Android may first hand over where the phone was a while ago.
            if (SystemClock.elapsedRealtimeNanos() - location.getElapsedRealtimeNanos() > OLDEST_READING_NS) return;
            JSObject reading = new JSObject();
            reading.put("latitude", location.getLatitude());
            reading.put("longitude", location.getLongitude());
            // Without an accuracy a reading proves nothing, so it counts as very rough.
            reading.put("accuracy", location.hasAccuracy() ? location.getAccuracy() : 100000);
            reading.put("mocked", isMocked(location));
            notifyListeners("reading", reading);
        }

        // Android 10 and older crash without these three.
        @Override
        public void onStatusChanged(String provider, int status, Bundle extras) {}

        @Override
        public void onProviderEnabled(String provider) {}

        @Override
        public void onProviderDisabled(String provider) {}
    };

    @SuppressWarnings("deprecation")
    private static boolean isMocked(Location location) {
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.S ? location.isMock() : location.isFromMockProvider();
    }

    @PluginMethod
    public void start(PluginCall call) {
        wanted = true;
        if (precise()) begin(call);
        // With only approximate location allowed, Android offers to change it to precise.
        else requestPermissionForAlias("location", call, "answered");
    }

    @PermissionCallback
    private void answered(PluginCall call) {
        if (!wanted) call.resolve();
        else if (precise()) begin(call);
        else if (getPermissionState("coarse") == PermissionState.GRANTED) {
            call.reject("Only approximate location is allowed.", "APPROXIMATE");
        } else call.reject("Location permission was refused.", "DENIED");
    }

    @PluginMethod
    public void stop(PluginCall call) {
        wanted = false;
        manager().removeUpdates(listener);
        call.resolve();
    }

    @Override
    protected void handleOnDestroy() {
        manager().removeUpdates(listener);
    }

    /** Approximate location can never be exact enough to check in. */
    private boolean precise() {
        return getPermissionState("location") == PermissionState.GRANTED;
    }

    private LocationManager manager() {
        return (LocationManager) getContext().getSystemService(Context.LOCATION_SERVICE);
    }

    @SuppressLint("MissingPermission")
    private void begin(PluginCall call) {
        LocationManager manager = manager();
        manager.removeUpdates(listener);
        boolean listening = false;
        for (String provider : new String[] { "fused", LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER }) {
            try {
                if (!manager.isProviderEnabled(provider)) continue;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    // Otherwise "fused" balances accuracy against battery and may leave GPS off.
                    LocationRequest exact = new LocationRequest.Builder(500)
                        .setQuality(LocationRequest.QUALITY_HIGH_ACCURACY)
                        .build();
                    manager.requestLocationUpdates(provider, exact, getContext().getMainExecutor(), listener);
                } else {
                    manager.requestLocationUpdates(provider, 500, 0, listener, Looper.getMainLooper());
                }
                listening = true;
            } catch (IllegalArgumentException | SecurityException missing) {
                // This phone has no such provider.
            }
        }
        if (listening) call.resolve();
        else call.reject("Location is turned off.", "OFF");
    }
}
