package com.ridesync.app.tracking;

import android.annotation.SuppressLint;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.provider.Settings;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * A small, draggable status bubble drawn over other apps (for example Google Maps navigation).
 * It shows one colour and one number so the group's state can be read at a glance; tapping it
 * brings RideSync to the front.
 */
final class RideOverlayBubble {

    private static final int SIZE_DP = 80;

    private final Context context;
    private final WindowManager windowManager;
    private LinearLayout view;
    private TextView primaryText;
    private TextView secondaryText;
    private GradientDrawable background;
    private WindowManager.LayoutParams layoutParams;

    RideOverlayBubble(Context context) {
        this.context = context;
        this.windowManager = (WindowManager) context.getSystemService(Context.WINDOW_SERVICE);
    }

    static boolean canDrawOverlays(Context context) {
        return Build.VERSION.SDK_INT < Build.VERSION_CODES.M || Settings.canDrawOverlays(context);
    }

    void show(RideGroupStatus status) {
        if (!canDrawOverlays(context)) {
            hide();
            return;
        }
        if (view == null && !attach()) return;
        bind(status);
    }

    void hide() {
        if (view == null) return;
        try {
            windowManager.removeView(view);
        } catch (IllegalArgumentException ignored) {
            // Already detached, for example after the permission was revoked.
        }
        view = null;
    }

    private boolean attach() {
        view = new LinearLayout(context);
        view.setOrientation(LinearLayout.VERTICAL);
        view.setGravity(Gravity.CENTER);
        view.setElevation(dp(6));

        background = new GradientDrawable();
        background.setShape(GradientDrawable.OVAL);
        background.setStroke(dp(3), Color.WHITE);
        view.setBackground(background);

        primaryText = createText(18, Typeface.BOLD);
        secondaryText = createText(11, Typeface.NORMAL);
        view.addView(primaryText);
        view.addView(secondaryText);

        layoutParams = new WindowManager.LayoutParams(
            dp(SIZE_DP),
            dp(SIZE_DP),
            overlayWindowType(),
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        );
        layoutParams.gravity = Gravity.TOP | Gravity.START;
        layoutParams.x = dp(12);
        layoutParams.y = dp(160);
        view.setOnTouchListener(new DragOrTapListener());

        try {
            windowManager.addView(view, layoutParams);
            return true;
        } catch (RuntimeException error) {
            // The overlay permission can be revoked between the check and this call.
            view = null;
            return false;
        }
    }

    private void bind(RideGroupStatus status) {
        background.setColor(colorFor(status.level));
        primaryText.setText(status.primaryText());
        secondaryText.setText(status.secondaryText());
        view.setContentDescription("RideSync: " + status.summary());
    }

    private TextView createText(int sizeSp, int style) {
        TextView text = new TextView(context);
        text.setTextColor(Color.WHITE);
        text.setTextSize(TypedValue.COMPLEX_UNIT_SP, sizeSp);
        text.setTypeface(Typeface.DEFAULT, style);
        text.setGravity(Gravity.CENTER);
        text.setMaxLines(1);
        text.setShadowLayer(dp(2), 0, 0, Color.argb(120, 0, 0, 0));
        return text;
    }

    private static int colorFor(RideGroupStatus.Level level) {
        switch (level) {
            case TOGETHER:
                return Color.rgb(0x1E, 0x8E, 0x3E);
            case SPREAD:
                return Color.rgb(0xC2, 0x5E, 0x00);
            case ATTENTION:
            case OFFLINE:
                return Color.rgb(0xC5, 0x22, 0x1F);
            default:
                return Color.rgb(0x5F, 0x63, 0x68);
        }
    }

    @SuppressWarnings("deprecation")
    private static int overlayWindowType() {
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
            ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
            : WindowManager.LayoutParams.TYPE_PHONE;
    }

    private void openApp() {
        Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
        if (launch == null) return;
        launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT);
        context.startActivity(launch);
    }

    private int dp(int value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }

    private final class DragOrTapListener implements View.OnTouchListener {
        private final int touchSlop = ViewConfiguration.get(context).getScaledTouchSlop();
        private int startX;
        private int startY;
        private float downRawX;
        private float downRawY;
        private boolean dragging;

        @SuppressLint("ClickableViewAccessibility")
        @Override
        public boolean onTouch(View touched, MotionEvent event) {
            switch (event.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    startX = layoutParams.x;
                    startY = layoutParams.y;
                    downRawX = event.getRawX();
                    downRawY = event.getRawY();
                    dragging = false;
                    return true;
                case MotionEvent.ACTION_MOVE:
                    float dx = event.getRawX() - downRawX;
                    float dy = event.getRawY() - downRawY;
                    if (!dragging && Math.hypot(dx, dy) > touchSlop) dragging = true;
                    if (dragging && view != null) {
                        layoutParams.x = startX + Math.round(dx);
                        layoutParams.y = startY + Math.round(dy);
                        windowManager.updateViewLayout(view, layoutParams);
                    }
                    return true;
                case MotionEvent.ACTION_UP:
                    if (!dragging) openApp();
                    return true;
                default:
                    return false;
            }
        }
    }
}
