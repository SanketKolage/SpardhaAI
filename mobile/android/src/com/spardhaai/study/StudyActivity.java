package com.spardhaai.study;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.content.Intent;
import android.net.Uri;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.*;
import android.widget.*;

public final class StudyActivity extends Activity {
    private WebView web;
    private TextView status;
    private ProgressBar progress;
    private String lastStudy=NavigationPolicy.ORIGIN+"/";
    private boolean failed=false;
    private final int green=Color.rgb(48,40,128);
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(green); getWindow().setNavigationBarColor(green);
        LinearLayout layout=new LinearLayout(this);layout.setOrientation(LinearLayout.VERTICAL);layout.setBackgroundColor(green);
        if(android.os.Build.VERSION.SDK_INT>=35) {
            layout.setOnApplyWindowInsetsListener((v,insets)->{
                android.graphics.Insets i=insets.getInsets(WindowInsets.Type.ime()|WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
                v.setPadding(i.left,i.top,i.right,i.bottom);return insets;
            });
        }
        LinearLayout bar=new LinearLayout(this);
        bar.setGravity(android.view.Gravity.END|android.view.Gravity.CENTER_VERTICAL);
        bar.setBackgroundColor(green);
        ImageButton reload=new ImageButton(this);
        reload.setImageResource(android.R.drawable.ic_popup_sync);
        reload.setColorFilter(Color.WHITE);
        reload.setBackground(new android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x40ffffff),new android.graphics.drawable.ColorDrawable(green),null));
        reload.setContentDescription("Reload / पुन्हा प्रयत्न");
        reload.setOnClickListener(v->{if(failed)open(lastStudy);else web.reload();});
        bar.addView(reload,new LinearLayout.LayoutParams(dp(48),dp(48)));
        layout.addView(bar,new LinearLayout.LayoutParams(-1,-2));
        if(android.os.Build.VERSION.SDK_INT>=33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT,this::studyBack);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);layout.addView(progress,new LinearLayout.LayoutParams(-1,dp(3)));
        status=new TextView(this);status.setBackgroundColor(Color.WHITE);status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);status.setPadding(dp(16),dp(10),dp(16),dp(10));status.setTextColor(green);status.setVisibility(View.GONE);layout.addView(status);
        web=new WebView(this); layout.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(layout);
        WebSettings settings=web.getSettings();
        settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSafeBrowsingEnabled(true);
        settings.setUserAgentString(settings.getUserAgentString()+" SpardhaAIStudyBeta/1.0");
        WebView.setWebContentsDebuggingEnabled(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request){
                if(!request.isForMainFrame())return true;
                String url=request.getUrl().toString();
                NavigationPolicy.Destination d=NavigationPolicy.classify(url,request.hasGesture());
                if(d==NavigationPolicy.Destination.STUDY)return false;
                if(d==NavigationPolicy.Destination.EXTERNAL){
                    try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}catch(Exception e){message("No browser available / ब्राउझर उपलब्ध नाही");}
                }
                return true;
            }
            @Override public void onPageStarted(WebView view,String url,android.graphics.Bitmap favicon){
                if(NavigationPolicy.classify(url,false)==NavigationPolicy.Destination.STUDY){lastStudy=url;failed=false;status.setVisibility(View.GONE);progress.setVisibility(View.VISIBLE);}
            }
            @Override public void onPageFinished(WebView view,String url){progress.setVisibility(View.GONE);if(!failed){status.setVisibility(View.GONE);applyPhoneStyle(view,url);}}
            @Override public void onReceivedError(WebView view,WebResourceRequest request,WebResourceError error){
                if(request.isForMainFrame()){failed=true;message("Connection unavailable. Tap Reload. / इंटरनेट उपलब्ध नाही. पुन्हा प्रयत्न करा.");}
            }
            @Override public void onReceivedHttpError(WebView view,WebResourceRequest request,WebResourceResponse error){
                if(request.isForMainFrame() && error.getStatusCode()>=400){failed=true;message("Service unavailable. Tap Reload. / सेवा उपलब्ध नाही. पुन्हा प्रयत्न करा.");}
            }
            @Override public void onReceivedSslError(WebView view,SslErrorHandler handler,android.net.http.SslError error){
                handler.cancel();failed=true;message("Secure connection failed. / सुरक्षित कनेक्शन अयशस्वी.");
            }
        });
        web.setWebChromeClient(new WebChromeClient(){@Override public void onProgressChanged(WebView v,int p){progress.setProgress(p);}});
        web.setDownloadListener((url,ua,disposition,mime,length)->message("Downloads and account export: use the website in your browser. / डाउनलोडसाठी ब्राउझर वापरा."));
        open(lastStudy);
    }
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private void applyPhoneStyle(WebView view,String url){
        if(NavigationPolicy.classify(url,false)!=NavigationPolicy.Destination.STUDY)return;
        try(java.io.InputStream in=getAssets().open("phone.css");
            java.util.Scanner scan=new java.util.Scanner(in,"UTF-8").useDelimiter("\\A")){
            String css=org.json.JSONObject.quote(scan.next());
            view.evaluateJavascript("(()=>{if(location.origin!=='"+NavigationPolicy.ORIGIN+"'||document.getElementById('mentrix-phone'))return;const s=document.createElement('style');s.id='mentrix-phone';s.textContent="+css+";document.head.appendChild(s)})()",null);
            try(java.io.InputStream js=getAssets().open("phone.js");
                java.util.Scanner code=new java.util.Scanner(js,"UTF-8").useDelimiter("\\A")){
                view.evaluateJavascript("if(location.origin==='"+NavigationPolicy.ORIGIN+"'){"+code.next()+"}",null);
            }
        }catch(java.io.IOException e){android.util.Log.w("Mentrix","Phone style unavailable");}
    }
    private void message(String text){status.setText(text);status.setVisibility(View.VISIBLE);progress.setVisibility(View.GONE);}
    private void open(String url){if(NavigationPolicy.classify(url,false)==NavigationPolicy.Destination.STUDY)web.loadUrl(url);}
    private void studyBack(){
        if(web==null||failed){finish();return;}
        String url=web.getUrl();
        if(NavigationPolicy.classify(url,false)!=NavigationPolicy.Destination.STUDY){finish();return;}
        if(!"/".equals(Uri.parse(url).getPath())){
            if(web.canGoBack())web.goBack();else open(NavigationPolicy.ORIGIN+"/");
            return;
        }
        web.evaluateJavascript("typeof window.mentrixBack==='function' && window.mentrixBack()",result->{
            if(!"true".equals(result)&&!isFinishing()&&!isDestroyed())finish();
        });
    }
    @Override public void onBackPressed(){studyBack();}
    @Override public void onDestroy(){if(web!=null){web.stopLoading();web.destroy();}super.onDestroy();}
}
