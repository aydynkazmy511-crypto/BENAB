package com.benab.app

import android.annotation.SuppressLint
import android.app.Activity
import android.os.Bundle
import android.graphics.Color
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import android.webkit.WebView
import android.webkit.WebViewClient
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings

class MainActivity : Activity() {

    private lateinit var webView: WebView
    private lateinit var message: TextView
    private lateinit var layout: LinearLayout

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        layout = LinearLayout(this)
        layout.orientation = LinearLayout.VERTICAL
        layout.setBackgroundColor(Color.WHITE)

        message = TextView(this)
        message.text = "در حال اتصال به BENAB..."
        message.textSize = 18f
        message.gravity = Gravity.CENTER
        layout.addView(message, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.MATCH_PARENT
        ))

        webView = WebView(this)
        webView.settings.javaScriptEnabled = true
        webView.settings.domStorageEnabled = true
        webView.settings.loadsImagesAutomatically = true
        webView.settings.cacheMode = WebSettings.LOAD_DEFAULT

        webView.webViewClient = object : WebViewClient() {
            override fun onPageStarted(
                view: WebView,
                url: String?,
                favicon: android.graphics.Bitmap?
            ) {
                message.visibility = View.VISIBLE
                message.text = "در حال بارگذاری BENAB..."
            }

            override fun onPageFinished(view: WebView, url: String?) {
                message.visibility = View.GONE
            }

            override fun onReceivedError(
                view: WebView,
                request: WebResourceRequest,
                error: android.webkit.WebResourceError
            ) {
                if (request.isForMainFrame) {
                    message.visibility = View.VISIBLE
                    message.text = "خطا در اتصال به BENAB\nلطفاً اینترنت را بررسی و دوباره تلاش کن."
                }
            }
        }

        webView.webChromeClient = WebChromeClient()
        setContentView(layout)
        layout.addView(webView)
        webView.loadUrl("https://benab.onrender.com")
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }
}
