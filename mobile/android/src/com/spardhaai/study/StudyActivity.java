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
        LinearLayout bar=new LinearLayout(this);bar.setOrientation(LinearLayout.HORIZONTAL);bar.setBackgroundColor(green);bar.setGravity(android.view.Gravity.CENTER_VERTICAL);
        boolean mr="mr".equals(java.util.Locale.getDefault().getLanguage());
        addButton(bar,mr?"अभ्यास":"Study",()->{open(NavigationPolicy.ORIGIN+"/");});
        addButton(bar,mr?"दैनिक":"Daily",()->open(NavigationPolicy.ORIGIN+"/daily"));
        addButton(bar,mr?"पुन्हा प्रयत्न":"Reload",()->{if(failed)open(lastStudy);else web.reload();});
        layout.addView(bar);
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
        }catch(java.io.IOException e){android.util.Log.w("Mentrix","Phone style unavailable");}
    }
    private void addButton(LinearLayout bar,String label,Runnable action){
        Button b=new Button(this); b.setText(label);b.setTextSize(14);b.setMinHeight(dp(48));b.setPadding(dp(4),dp(6),dp(4),dp(6)); b.setAllCaps(false);b.setTextColor(Color.WHITE);b.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(0x40ffffff),new android.graphics.drawable.ColorDrawable(green),null));
        b.setOnClickListener(v->action.run());bar.addView(b,new LinearLayout.LayoutParams(0,-2,1));
    }
    private void message(String text){status.setText(text);status.setVisibility(View.VISIBLE);progress.setVisibility(View.GONE);}
    private void open(String url){if(NavigationPolicy.classify(url,false)==NavigationPolicy.Destination.STUDY)web.loadUrl(url);}
    @Override public void onBackPressed(){if(web.canGoBack())web.goBack();else super.onBackPressed();}
    @Override public void onDestroy(){if(web!=null){web.stopLoading();web.destroy();}super.onDestroy();}
}
