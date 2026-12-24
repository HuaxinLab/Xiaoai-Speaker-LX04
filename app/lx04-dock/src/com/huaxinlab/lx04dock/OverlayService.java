package com.huaxinlab.lx04dock;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.app.usage.UsageEvents;
import android.app.usage.UsageStatsManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.ImageView;

public class OverlayService extends Service {
    private static final String TARGET_PKG = "net.oxog.phonebox.deskpanel";
    private static final String TARGET_ACT = "net.oxog.phonebox.deskpanel.MainActivity";
    private static final String CHANNEL_ID = "lx04_dock_channel";
    private static final String PREFS = "dock_prefs";

    private WindowManager wm;
    private WindowManager.LayoutParams lp;
    private View rootView;
    private Handler handler;
    private boolean phoneboxForeground = false;

    private final Runnable pollTask = new Runnable() {
        @Override
        public void run() {
            updateVisibility();
            handler.postDelayed(this, 1200);
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        startMinimalForeground();
        setupOverlay();
        handler = new Handler(Looper.getMainLooper());
        handler.post(pollTask);
    }

    private void startMinimalForeground() {
        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        NotificationChannel ch = new NotificationChannel(
                CHANNEL_ID, "PhoneBox Dock", NotificationManager.IMPORTANCE_MIN);
        ch.setShowBadge(false);
        nm.createNotificationChannel(ch);
        Notification n = new Notification.Builder(this, CHANNEL_ID)
                .setContentTitle("PhoneBox Dock")
                .setSmallIcon(android.R.drawable.ic_menu_compass)
                .build();
        startForeground(104, n);
    }

    private int dp(int v) {
        return Math.round(TypedValue.applyDimension(
                TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    private void setupOverlay() {
        wm = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
        DisplayMetrics dm = getResources().getDisplayMetrics();
        int size = dp(46);
        int pad = dp(6);

        FrameLayout box = new FrameLayout(this);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.argb(195, 22, 24, 30));
        bg.setCornerRadius(dp(12));
        bg.setStroke(dp(1), Color.argb(110, 255, 255, 255));
        box.setBackground(bg);
        box.setPadding(pad, pad, pad, pad);
        box.setElevation(dp(4));

        ImageView icon = new ImageView(this);
        icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
        try {
            Drawable d = getPackageManager().getApplicationIcon(TARGET_PKG);
            icon.setImageDrawable(d);
        } catch (Exception e) {
            icon.setImageResource(android.R.drawable.ic_menu_view);
        }
        box.addView(icon, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT));

        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        int defaultX = dm.widthPixels - size - dp(16);
        int defaultY = dm.heightPixels - size - dp(16);

        lp = new WindowManager.LayoutParams(
                size,
                size,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                        | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
                PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.TOP | Gravity.START;
        lp.x = sp.getInt("x", defaultX);
        lp.y = sp.getInt("y", defaultY);

        box.setOnTouchListener(new View.OnTouchListener() {
            private int startX, startY;
            private float downRawX, downRawY;
            private boolean dragged;

            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getAction()) {
                    case MotionEvent.ACTION_DOWN:
                        startX = lp.x;
                        startY = lp.y;
                        downRawX = e.getRawX();
                        downRawY = e.getRawY();
                        dragged = false;
                        v.setAlpha(0.7f);
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        int dx = Math.round(e.getRawX() - downRawX);
                        int dy = Math.round(e.getRawY() - downRawY);
                        if (Math.abs(dx) > dp(6) || Math.abs(dy) > dp(6)) {
                            dragged = true;
                        }
                        if (dragged) {
                            lp.x = Math.max(0, Math.min(dm.widthPixels - size, startX + dx));
                            lp.y = Math.max(0, Math.min(dm.heightPixels - size, startY + dy));
                            wm.updateViewLayout(rootView, lp);
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                    case MotionEvent.ACTION_CANCEL:
                        v.setAlpha(1.0f);
                        if (dragged) {
                            sp.edit().putInt("x", lp.x).putInt("y", lp.y).apply();
                        } else if (e.getAction() == MotionEvent.ACTION_UP) {
                            launchPhoneBox();
                        }
                        return true;
                }
                return false;
            }
        });

        rootView = box;
        wm.addView(rootView, lp);
    }

    private void launchPhoneBox() {
        try {
            Intent intent = new Intent(Intent.ACTION_MAIN);
            intent.addCategory(Intent.CATEGORY_LAUNCHER);
            intent.setComponent(new ComponentName(TARGET_PKG, TARGET_ACT));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
            startActivity(intent);
            phoneboxForeground = true;
            if (rootView != null) {
                rootView.setVisibility(View.GONE);
            }
        } catch (Exception ignored) {
        }
    }

    private void updateVisibility() {
        if (rootView == null) return;
        try {
            UsageStatsManager usm = (UsageStatsManager) getSystemService(Context.USAGE_STATS_SERVICE);
            long now = System.currentTimeMillis();
            UsageEvents events = usm.queryEvents(now - 10_000L, now);
            UsageEvents.Event ev = new UsageEvents.Event();
            String lastPkg = null;
            while (events.hasNextEvent()) {
                events.getNextEvent(ev);
                if (ev.getEventType() == UsageEvents.Event.MOVE_TO_FOREGROUND) {
                    lastPkg = ev.getPackageName();
                }
            }
            if (lastPkg != null) {
                phoneboxForeground = TARGET_PKG.equals(lastPkg);
            }
            int want = phoneboxForeground ? View.GONE : View.VISIBLE;
            if (rootView.getVisibility() != want) {
                rootView.setVisibility(want);
            }
        } catch (Exception ignored) {
            rootView.setVisibility(View.VISIBLE);
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        if (handler != null) handler.removeCallbacks(pollTask);
        if (wm != null && rootView != null) {
            try {
                wm.removeView(rootView);
            } catch (Exception ignored) {
            }
        }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
