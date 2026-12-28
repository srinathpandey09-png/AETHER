package org.aether.research

import android.app.Activity
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast

/**
 * AETHER Android shell.
 *
 * The website remains the complete product interface: its own branding,
 * navigation drawer, authentication-aware account links and page layouts
 * are rendered directly by the live AETHER site. The Android layer adds
 * only restrained editorial framing, native file picking and app lifecycle
 * handling. No duplicate navigation is created here.
 */
class MainActivity : Activity() {
    private val siteHost = "aether-tm1n.onrender.com"
    private val night = Color.rgb(7, 11, 20)
    private val hairline = Color.rgb(32, 47, 65)
    private val accent = Color.rgb(124, 233, 237)
    private val softText = Color.rgb(157, 177, 195)

    private lateinit var web: WebView
    private lateinit var progress: ProgressBar
    private lateinit var offlinePanel: LinearLayout
    private var fileChooser: ValueCallback<Array<Uri>>? = null
    private val filePickerRequest = 4101

    private fun dp(value: Int): Int =
        (value * resources.displayMetrics.density + 0.5f).toInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        window.statusBarColor = night
        window.navigationBarColor = night
        window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = 0

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(night)
            fitsSystemWindows = true
        }
        setContentView(root)

        // Quiet editorial framing — deliberately no second logo or navigation.
        root.addView(editorialLine(
            "Every discovery begins with a question.",
            top = true
        ), LinearLayout.LayoutParams(-1, dp(38)))

        progress = ProgressBar(
            this, null, android.R.attr.progressBarStyleHorizontal
        ).apply {
            max = 100
            progressTintList = android.content.res.ColorStateList.valueOf(accent)
            indeterminateTintList = android.content.res.ColorStateList.valueOf(accent)
        }
        root.addView(progress, LinearLayout.LayoutParams(-1, dp(2)))

        val content = FrameLayout(this)
        root.addView(content, LinearLayout.LayoutParams(-1, 0, 1f))

        web = WebView(this).apply {
            setBackgroundColor(night)
            overScrollMode = View.OVER_SCROLL_NEVER
        }
        content.addView(web, FrameLayout.LayoutParams(-1, -1))

        offlinePanel = createOfflinePanel().apply { visibility = View.GONE }
        content.addView(offlinePanel, FrameLayout.LayoutParams(-1, -1))

        root.addView(editorialLine(
            "Look closer. Think deeper. Keep wondering.",
            top = false
        ), LinearLayout.LayoutParams(-1, dp(36)))

        configureWebView()

        if (savedInstanceState != null) {
            val restored = web.restoreState(savedInstanceState)
            if (restored == null) web.loadUrl("https://$siteHost/")
        } else {
            val requestedPath = intent.getStringExtra("open_path")
            web.loadUrl(if (requestedPath.isNullOrBlank()) {
                "https://$siteHost/"
            } else {
                internalUrl(requestedPath)
            })
        }
    }

    private fun editorialLine(message: String, top: Boolean): View {
        val holder = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(16), 0, dp(16), 0)
            setBackgroundColor(night)
        }
        val label = TextView(this).apply {
            text = message
            gravity = Gravity.CENTER
            textSize = if (top) 10.5f else 9.5f
            letterSpacing = if (top) 0.035f else 0.10f
            setTextColor(if (top) Color.rgb(213, 224, 235) else softText)
            typeface = Typeface.create(
                if (top) "serif" else "sans-serif-medium",
                Typeface.NORMAL
            )
            maxLines = 1
            includeFontPadding = false
        }
        holder.addView(label, LinearLayout.LayoutParams(-1, -2))
        val rule = View(this).apply { setBackgroundColor(hairline) }
        holder.addView(
            rule,
            LinearLayout.LayoutParams(-1, dp(1)).apply {
                if (top) topMargin = dp(8) else bottomMargin = dp(7)
            }
        )
        return holder
    }

    private fun configureWebView() {
        CookieManager.getInstance().apply {
            setAcceptCookie(true)
            setAcceptThirdPartyCookies(web, true)
        }

        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            loadsImagesAutomatically = true
            useWideViewPort = true
            loadWithOverviewMode = true
            allowFileAccess = false
            allowContentAccess = true
            javaScriptCanOpenWindowsAutomatically = false
            setSupportMultipleWindows(false)
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            userAgentString = userAgentString + " AETHERAndroidApp/1.2"
        }

        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(
                view: WebView,
                request: WebResourceRequest
            ): Boolean {
                val uri = request.url
                if (uri.scheme == "https" && uri.host.equals(siteHost, true)) {
                    return false
                }
                return try {
                    startActivity(Intent(Intent.ACTION_VIEW, uri))
                    true
                } catch (_: ActivityNotFoundException) {
                    Toast.makeText(
                        this@MainActivity,
                        "No app can open this link.",
                        Toast.LENGTH_SHORT
                    ).show()
                    true
                }
            }

            override fun onPageStarted(
                view: WebView,
                url: String,
                favicon: android.graphics.Bitmap?
            ) {
                progress.visibility = View.VISIBLE
                progress.progress = 8
                offlinePanel.visibility = View.GONE
            }

            override fun onPageFinished(view: WebView, url: String) {
                progress.visibility = View.GONE
                offlinePanel.visibility = View.GONE
            }

            override fun onReceivedError(
                view: WebView,
                request: WebResourceRequest,
                error: WebResourceError
            ) {
                if (request.isForMainFrame) {
                    progress.visibility = View.GONE
                    offlinePanel.visibility = View.VISIBLE
                }
            }
        }

        web.webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView, value: Int) {
                progress.progress = value
                progress.visibility = if (value >= 100) View.GONE else View.VISIBLE
            }

            override fun onShowFileChooser(
                view: WebView,
                callback: ValueCallback<Array<Uri>>,
                params: FileChooserParams
            ): Boolean {
                fileChooser?.onReceiveValue(null)
                fileChooser = callback
                return try {
                    startActivityForResult(params.createIntent(), filePickerRequest)
                    true
                } catch (_: ActivityNotFoundException) {
                    fileChooser = null
                    false
                }
            }
        }
    }

    private fun createOfflinePanel(): LinearLayout {
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(28), dp(24), dp(28), dp(24))
            setBackgroundColor(night)
        }
        panel.addView(TextView(this).apply {
            text = "A CONNECTION AWAY"
            gravity = Gravity.CENTER
            textSize = 10f
            letterSpacing = 0.18f
            setTextColor(accent)
        })
        panel.addView(TextView(this).apply {
            text = "The questions can wait.\nThe curiosity need not."
            gravity = Gravity.CENTER
            textSize = 25f
            setTextColor(Color.WHITE)
            typeface = Typeface.create("serif", Typeface.NORMAL)
            setPadding(0, dp(14), 0, dp(10))
        })
        panel.addView(TextView(this).apply {
            text = "Reconnect to the internet to continue exploring AETHER."
            gravity = Gravity.CENTER
            textSize = 13f
            setTextColor(softText)
            setPadding(0, 0, 0, dp(22))
        })
        panel.addView(TextView(this).apply {
            text = "RETRY  ↗"
            gravity = Gravity.CENTER
            textSize = 12f
            letterSpacing = 0.08f
            setTextColor(night)
            setPadding(dp(28), dp(13), dp(28), dp(13))
            background = GradientDrawable().apply {
                setColor(accent)
                cornerRadius = dp(28).toFloat()
            }
            setOnClickListener {
                offlinePanel.visibility = View.GONE
                web.reload()
            }
        })
        return panel
    }

    private fun internalUrl(path: String): String {
        val normalized = if (path.startsWith("/")) path else "/$path"
        return "https://$siteHost$normalized"
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == filePickerRequest) {
            val result = if (resultCode == RESULT_OK) {
                WebChromeClient.FileChooserParams.parseResult(resultCode, data)
            } else null
            fileChooser?.onReceiveValue(result)
            fileChooser = null
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        if (::web.isInitialized) web.saveState(outState)
    }

    override fun onPause() {
        if (::web.isInitialized) web.onPause()
        CookieManager.getInstance().flush()
        super.onPause()
    }

    override fun onResume() {
        super.onResume()
        if (::web.isInitialized) web.onResume()
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (::web.isInitialized && web.canGoBack()) {
            web.goBack()
        } else {
            AlertDialog.Builder(this)
                .setTitle("Leave AETHER?")
                .setMessage("Are you sure you want to exit AETHER?")
                .setNegativeButton("Stay", null)
                .setPositiveButton("Exit") { _, _ -> finish() }
                .show()
        }
    }

    override fun onDestroy() {
        fileChooser?.onReceiveValue(null)
        if (::web.isInitialized) {
            web.stopLoading()
            web.destroy()
        }
        super.onDestroy()
    }
}
