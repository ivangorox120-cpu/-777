package org.gusigame.welcome;
import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.SystemClock;
import android.view.*;
import android.widget.*;
import java.io.*;
import com.epicgames.unreal.SplashActivity;

public final class Welcome implements DialogInterface.OnClickListener {
    private final SplashActivity owner;
    private final Intent game;
    private AlertDialog alert;
    private ProgressBar bar;
    private TextView progress;
    private boolean waiting, preparing, launched;
    private volatile boolean closed;
    private long nextUpdate;
    private Welcome(SplashActivity owner, Intent game) {this.owner=owner;this.game=game;}
    private boolean active() {return !closed && !owner.isFinishing() && !owner.isDestroyed();}
    public static void show(SplashActivity owner, Intent game) {
        if (owner.isDestroyed() || owner.isFinishing() || owner.gusiWelcome!=null) return;
        Welcome w=new Welcome(owner,game);
        owner.gusiWelcome=w;
        try {
            w.alert=new AlertDialog.Builder(owner,AlertDialog.THEME_DEVICE_DEFAULT_DARK)
                .setTitle("Reflux Player · Hector6729")
                .setMessage("ЭТОТ ПОРТ БЫЛ СДЕЛАН С ЛЮБОВЬЮ ОТ GusiGame")
                .setCancelable(false)
                .setPositiveButton("Подписаться на канал",w)
                .setNegativeButton("Пропустить",w).create();
            w.alert.setCanceledOnTouchOutside(false);
            w.alert.show();
        } catch(RuntimeException e) {w.begin();}
    }
    private void dismiss() {
        if (alert!=null) {
            try {alert.dismiss();} catch (RuntimeException ignored) {}
            alert=null;
        }
    }
    @Override public void onClick(DialogInterface dialog,int button) {
        if (waiting || preparing || launched || !active()) return;
        dismiss();
        if (button==DialogInterface.BUTTON_POSITIVE) {
            try {
                waiting=true;
                owner.startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("https://t.me/GusiGame_TG")));
                return;
            } catch(Exception e) {waiting=false;}
        }
        begin();
    }
    public void resume() {
        if (waiting && active()) {waiting=false;begin();}
    }
    public void dispose() {closed=true;dismiss();}
    private int dp(int d) {return Math.round(d*owner.getResources().getDisplayMetrics().density);}
    private void update(long done,long total) {
        if(!active() || !preparing || launched) return;
        if(bar==null) {
            LinearLayout body = new LinearLayout(owner);
            body.setOrientation(LinearLayout.VERTICAL);
            body.setPadding(dp(24),dp(16),dp(24),dp(26));
            progress = new TextView(owner);
            progress.setTextSize(16); progress.setTextColor(0xffefefef);
            progress.setPadding(0,0,0,dp(9));
            body.addView(progress);
            bar = new ProgressBar(owner,null,android.R.attr.progressBarStyleHorizontal);
            bar.setIndeterminate(false); bar.setMax(1000);
            body.addView(bar,new LinearLayout.LayoutParams(-1,dp(12)));
            alert = new AlertDialog.Builder(owner,AlertDialog.THEME_DEVICE_DEFAULT_DARK)
                .setTitle("Подготовка игры").setView(body).setCancelable(false).create();
            alert.setCanceledOnTouchOutside(false);
            alert.show();
        }
        bar.setProgress((int)(done*1000/total));
        progress.setText((done*100/total)+" %    ·    "+(done/1048576)+" из "+(total/1048576)+" МБ");
    }
    private void begin() {
        if(preparing || launched || !active()) return;
        dismiss();
        bar=null; progress=null; nextUpdate=0;
        preparing=true;
        owner.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        new Thread(()->{
            try {
                File base=owner.getExternalFilesDir(null);
                File apk=new File(owner.getApplicationInfo().sourceDir);
                OfflineData.ensure(apk,base,(done,total)->{
                    if(closed) throw new InterruptedIOException();
                    long now=SystemClock.elapsedRealtime();
                    if(now>=nextUpdate || done==total) {
                        nextUpdate=now+160;
                        owner.runOnUiThread(()->update(done,total));
                    }
                });
                owner.runOnUiThread(this::play);
            } catch(Exception e) {
                if(!closed) owner.runOnUiThread(()->failed(e));
            }
        },"LocalGameData").start();
    }
    private void failed(Exception e) {
        preparing=false;
        if(!active())return;
        owner.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        dismiss();
        String message=e.getMessage();
        if(message==null || message.isEmpty()) message="Проверь свободное место и нажми «Повторить».";
        alert=new AlertDialog.Builder(owner,AlertDialog.THEME_DEVICE_DEFAULT_DARK)
                .setTitle("Не удалось подготовить игру")
                .setMessage(message).setCancelable(false)
                .setPositiveButton("Повторить",(d,k)->begin())
                .setNegativeButton("Выйти",(d,k)->owner.finish()).show();
    }
    private void play() {
        if(!active() || launched) return;
        preparing=false;
        launched=true;
        dismiss();
        owner.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        try {
            owner.startActivity(game);
            owner.finish();
            owner.overridePendingTransition(0,0);
        } catch(Exception e) {launched=false;failed(e);}
    }
}
