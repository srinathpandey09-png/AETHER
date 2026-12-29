package org.aether.research

import android.app.Activity
import android.app.Dialog
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.Window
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
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private val siteHost = "aether-tm1n.onrender.com"
    private val night = Color.rgb(7, 11, 20)
    private val panel = Color.rgb(13, 23, 39)
    private val hairline = Color.rgb(37, 58, 78)
    private val accent = Color.rgb(124, 233, 237)
    private val violet = Color.rgb(169, 149, 255)
    private val softText = Color.rgb(157, 177, 195)

    private lateinit var web: WebView
    private lateinit var progress: ProgressBar
    private lateinit var offlinePanel: ScrollView
    private lateinit var arrivalPanel: LinearLayout
    private val mainHandler = Handler(Looper.getMainLooper())
    private lateinit var offlinePrompt: TextView
    private var fileChooser: ValueCallback<Array<Uri>>? = null
    private val filePickerRequest = 4101
    private var promptIndex = 0
    private var mainFrameFailed = false
    private var pendingUrl = "https://$siteHost/"
    private var networkCallback: ConnectivityManager.NetworkCallback? = null
    private val researchPrompts = listOf(
        "A shadow changes length during the day. What variables could explain the pattern?",
        "Two plants receive different amounts of light. What would you measure before drawing a conclusion?",
        "A repeated pattern appears in a number sequence. What is the simplest rule that might explain it?",
        "A metal object feels colder than wood in the same room. What could an experiment test?",
        "You notice an unexpected result. What evidence would make you revise your first hypothesis?"
    )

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
        root.addView(editorialLine("Every discovery begins with a question.", true),
            LinearLayout.LayoutParams(-1, dp(38)))

        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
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
        arrivalPanel = createArrivalPanel()
        content.addView(arrivalPanel, FrameLayout.LayoutParams(-1, -1))
        root.addView(editorialLine("Look closer. Think deeper. Keep wondering.", false),
            LinearLayout.LayoutParams(-1, dp(36)))

        configureWebView()
        if (savedInstanceState != null) {
            if (web.restoreState(savedInstanceState) == null) web.loadUrl("https://$siteHost/")
        } else {
            val path = intent.getStringExtra("open_path")
            pendingUrl = if (path.isNullOrBlank()) "https://$siteHost/" else internalUrl(path)
            if (isOnline()) {
                arrivalPanel.visibility = View.VISIBLE
                web.loadUrl(pendingUrl)
            } else {
                arrivalPanel.visibility = View.GONE
                showOffline()
            }
        }
        registerNetworkMonitor()
    }

    private fun editorialLine(message: String, top: Boolean): View {
        val holder = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(16), 0, dp(16), 0)
            setBackgroundColor(night)
        }
        holder.addView(TextView(this).apply {
            text = message
            gravity = Gravity.CENTER
            textSize = if (top) 10.5f else 9.5f
            letterSpacing = if (top) 0.035f else 0.10f
            setTextColor(if (top) Color.rgb(213, 224, 235) else softText)
            typeface = Typeface.create(if (top) "serif" else "sans-serif-medium", Typeface.NORMAL)
            maxLines = 1
            includeFontPadding = false
        }, LinearLayout.LayoutParams(-1, -2))
        holder.addView(View(this).apply { setBackgroundColor(hairline) },
            LinearLayout.LayoutParams(-1, dp(1)).apply {
                if (top) topMargin = dp(8) else bottomMargin = dp(7)
            })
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
            userAgentString = userAgentString + " AETHERAndroidApp/1.3"
        }
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val uri = request.url
                if (uri.scheme == "https" && uri.host.equals(siteHost, true)) return false
                return try {
                    startActivity(Intent(Intent.ACTION_VIEW, uri))
                    true
                } catch (_: ActivityNotFoundException) {
                    Toast.makeText(this@MainActivity, "No app can open this link.", Toast.LENGTH_SHORT).show()
                    true
                }
            }
            override fun onPageStarted(view: WebView, url: String, favicon: android.graphics.Bitmap?) {
                mainFrameFailed = false
                progress.visibility = View.VISIBLE
                progress.progress = 8
                offlinePanel.visibility = View.GONE
                if (!mainFrameFailed) arrivalPanel.visibility = View.VISIBLE
            }
            override fun onPageFinished(view: WebView, url: String) {
                progress.visibility = View.GONE
                if (mainFrameFailed) return
                offlinePanel.visibility = View.GONE
                view.evaluateJavascript("""(function(){var t=((document.title||'')+' '+(document.body?document.body.innerText:'')).toLowerCase();return /waking up|spinning up|service is starting|starting your service|getting your service ready|deploying your service|application failed to respond/.test(t);})()""") { result ->
                    if (result == "true") {
                        arrivalPanel.visibility = View.VISIBLE
                        mainHandler.postDelayed({
                            if (!isFinishing && !isDestroyed && arrivalPanel.visibility == View.VISIBLE && isOnline()) view.reload()
                        }, 5000L)
                    } else {
                        arrivalPanel.visibility = View.GONE
                    }
                }
            }
            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) {
                    mainFrameFailed = true
                    arrivalPanel.visibility = View.GONE
                    showOffline()
                }
            }
            override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, errorResponse: android.webkit.WebResourceResponse) {
                if (request.isForMainFrame && errorResponse.statusCode >= 500) {
                    arrivalPanel.visibility = View.VISIBLE
                    progress.visibility = View.GONE
                    mainHandler.postDelayed({
                        if (!isFinishing && !isDestroyed && arrivalPanel.visibility == View.VISIBLE && isOnline()) view.reload()
                    }, 5000L)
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

    private fun isOnline(): Boolean {
        return try {
            val manager = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
            val network = manager.activeNetwork ?: return false
            val capabilities = manager.getNetworkCapabilities(network) ?: return false
            capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
                capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
        } catch (_: SecurityException) {
            false
        } catch (_: RuntimeException) {
            false
        }
    }

    private fun registerNetworkMonitor() {
        val manager = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onLost(network: android.net.Network) {
                runOnUiThread {
                    if (!isOnline()) {
                        mainFrameFailed = true
                        showOffline()
                    }
                }
            }
        }
        networkCallback = callback
        try {
            val request = NetworkRequest.Builder()
                .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .build()
            manager.registerNetworkCallback(request, callback)
        } catch (_: Exception) { }
    }

    private fun showOffline() {
        progress.visibility = View.GONE
        arrivalPanel.visibility = View.GONE
        offlinePanel.visibility = View.VISIBLE
        offlinePanel.bringToFront()
    }

    private fun createArrivalPanel(): LinearLayout {
        val page = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(30), dp(28), dp(30), dp(28))
            setBackgroundColor(night)
        }
        page.addView(TextView(this).apply {
            text = "A"
            gravity = Gravity.CENTER
            textSize = 76f
            letterSpacing = -0.08f
            typeface = Typeface.create("sans-serif-light", Typeface.NORMAL)
            setTextColor(accent)
            includeFontPadding = false
        }, LinearLayout.LayoutParams(-1, dp(100)))
        page.addView(TextView(this).apply {
            text = "A E T H E R"
            gravity = Gravity.CENTER
            textSize = 12f
            letterSpacing = 0.34f
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            setTextColor(Color.WHITE)
            setPadding(0, dp(8), 0, dp(8))
        })
        page.addView(View(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(Color.TRANSPARENT, accent, violet, Color.TRANSPARENT))
        }, LinearLayout.LayoutParams(dp(126), dp(1)).apply {
            gravity = Gravity.CENTER
            topMargin = dp(14)
            bottomMargin = dp(22)
        })
        page.addView(TextView(this).apply {
            text = "A quieter moment before discovery."
            gravity = Gravity.CENTER
            textSize = 22f
            setTextColor(Color.WHITE)
            typeface = Typeface.create("serif", Typeface.NORMAL)
            setPadding(0, 0, 0, dp(10))
        })
        page.addView(TextView(this).apply {
            text = "Preparing your space for discovery…"
            gravity = Gravity.CENTER
            textSize = 13f
            setTextColor(softText)
            setPadding(dp(8), 0, dp(8), dp(24))
        })
        page.addView(ProgressBar(this).apply {
            indeterminateTintList = android.content.res.ColorStateList.valueOf(accent)
        }, LinearLayout.LayoutParams(dp(30), dp(30)).apply { gravity = Gravity.CENTER })
        page.addView(TextView(this).apply {
            text = "THOUGHT TAKES TIME. SO DOES THE UNIVERSE."
            gravity = Gravity.CENTER
            textSize = 8.5f
            letterSpacing = 0.13f
            setTextColor(Color.rgb(104, 128, 150))
            setPadding(0, dp(30), 0, 0)
        })
        return page
    }

    private fun createOfflinePanel(): ScrollView {
        val scroll = ScrollView(this).apply {
            isFillViewport = true
            overScrollMode = View.OVER_SCROLL_IF_CONTENT_SCROLLS
            setBackgroundColor(night)
        }
        val outer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(26), dp(20), dp(26), dp(20))
            setBackgroundColor(night)
        }
        val orbit = TextView(this).apply {
            text = "◎"
            textSize = 68f
            gravity = Gravity.CENTER
            setTextColor(accent)
            typeface = Typeface.create("sans-serif-light", Typeface.NORMAL)
        }
        outer.addView(orbit, LinearLayout.LayoutParams(-1, dp(82)))
        outer.addView(TextView(this).apply {
            text = "SIGNAL OUT OF RANGE"
            gravity = Gravity.CENTER
            textSize = 10f
            letterSpacing = 0.22f
            setTextColor(accent)
        })
        outer.addView(TextView(this).apply {
            text = "The world is still full of questions."
            gravity = Gravity.CENTER
            textSize = 24f
            setTextColor(Color.WHITE)
            typeface = Typeface.create("serif", Typeface.NORMAL)
            setPadding(0, dp(12), 0, dp(8))
        })
        outer.addView(TextView(this).apply {
            text = "AETHER cannot reach the research commons right now. Check your connection, then try again."
            gravity = Gravity.CENTER
            textSize = 13f
            setTextColor(softText)
            setPadding(dp(8), 0, dp(8), dp(18))
        })

        val retry = actionButton("TRY AGAIN  ↗", accent, night) {
            if (isOnline()) {
                mainFrameFailed = false
                offlinePanel.visibility = View.GONE
                web.loadUrl(pendingUrl)
            } else {
                Toast.makeText(this, "Still offline. Check Wi-Fi or mobile data.", Toast.LENGTH_SHORT).show()
            }
        }
        outer.addView(retry, LinearLayout.LayoutParams(-1, dp(48)).apply {
            leftMargin = dp(22); rightMargin = dp(22); bottomMargin = dp(18)
        })

        val activityCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(17), dp(15), dp(17), dp(14))
            background = rounded(panel, dp(17), hairline)
        }
        activityCard.addView(TextView(this).apply {
            text = "FIELD NOTE  /  OFFLINE EXERCISE"
            textSize = 9f
            letterSpacing = 0.14f
            setTextColor(violet)
        })
        offlinePrompt = TextView(this).apply {
            text = researchPrompts[0]
            textSize = 14f
            setTextColor(Color.WHITE)
            typeface = Typeface.create("serif", Typeface.NORMAL)
            setPadding(0, dp(10), 0, dp(12))
        }
        activityCard.addView(offlinePrompt)
        activityCard.addView(actionButton("ANOTHER QUESTION  ↻", Color.TRANSPARENT, accent) {
            promptIndex = (promptIndex + 1) % researchPrompts.size
            offlinePrompt.text = researchPrompts[promptIndex]
        }, LinearLayout.LayoutParams(-1, dp(42)))
        outer.addView(activityCard, LinearLayout.LayoutParams(-1, -2).apply {
            topMargin = dp(4)
            leftMargin = dp(2)
            rightMargin = dp(2)
        })
        outer.addView(TextView(this).apply {
            text = "Your next discovery can begin with a thought."
            gravity = Gravity.CENTER
            textSize = 10f
            setTextColor(softText)
            setPadding(0, dp(14), 0, 0)
        })
        scroll.addView(outer, android.view.ViewGroup.LayoutParams(-1, -2))
        return scroll
    }

    private fun actionButton(label: String, fill: Int, textColor: Int, action: () -> Unit): TextView {
        return TextView(this).apply {
            text = label
            gravity = Gravity.CENTER
            textSize = 11f
            letterSpacing = 0.08f
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            setTextColor(textColor)
            background = rounded(fill, dp(26), if (fill == Color.TRANSPARENT) hairline else fill)
            isClickable = true
            isFocusable = true
            setOnClickListener { action() }
        }
    }

    private fun rounded(color: Int, radius: Int, stroke: Int): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = radius.toFloat()
            setStroke(dp(1), stroke)
        }

    private fun internalUrl(path: String): String {
        val normalized = if (path.startsWith("/")) path else "/$path"
        return "https://$siteHost$normalized"
    }

    private fun showExitDialog() {
        val dialog = Dialog(this)
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(dp(24), dp(24), dp(24), dp(20))
            background = rounded(panel, dp(24), hairline)
        }
        card.addView(TextView(this).apply {
            text = "A  /  E  T  H  E  R"
            textSize = 10f
            letterSpacing = 0.16f
            gravity = Gravity.CENTER
            setTextColor(accent)
        })
        card.addView(TextView(this).apply {
            text = "One last thought?"
            textSize = 25f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            typeface = Typeface.create("serif", Typeface.NORMAL)
            setPadding(0, dp(13), 0, dp(6))
        })
        card.addView(TextView(this).apply {
            text = "There are always more questions waiting to be explored. Would you like to stay a little longer?"
            textSize = 13f
            gravity = Gravity.CENTER
            setTextColor(softText)
            setPadding(dp(2), 0, dp(2), dp(22))
        })
        card.addView(actionButton("STAY CURIOUS  ·  STAY HERE", accent, night) {
            dialog.dismiss()
        }, LinearLayout.LayoutParams(-1, dp(48)).apply { bottomMargin = dp(10) })
        card.addView(actionButton("LEAVE AETHER", Color.TRANSPARENT, softText) {
            dialog.dismiss()
            finish()
        }, LinearLayout.LayoutParams(-1, dp(44)))
        card.addView(TextView(this).apply {
            text = "YOUR CURIOSITY WILL BE RIGHT HERE."
            textSize = 8f
            letterSpacing = 0.12f
            gravity = Gravity.CENTER
            setTextColor(Color.rgb(104, 128, 150))
            setPadding(0, dp(18), 0, 0)
        })
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE)
        dialog.setContentView(card)
        dialog.setCancelable(true)
        dialog.window?.apply {
            setBackgroundDrawableResource(android.R.color.transparent)
            setDimAmount(0.78f)
            addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND)
            setLayout((resources.displayMetrics.widthPixels - dp(42)).coerceAtLeast(dp(280)), -2)
        }
        dialog.show()
        dialog.window?.setBackgroundDrawableResource(android.R.color.transparent)
        dialog.window?.setLayout((resources.displayMetrics.widthPixels - dp(42)).coerceAtLeast(dp(280)), -2)
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == filePickerRequest) {
            val result = if (resultCode == RESULT_OK) WebChromeClient.FileChooserParams.parseResult(resultCode, data) else null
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
        if (::web.isInitialized && offlinePanel.visibility == View.VISIBLE) {
            offlinePanel.visibility = View.GONE
            arrivalPanel.visibility = View.VISIBLE
            web.reload()
        } else if (::web.isInitialized && web.canGoBack()) {
            web.goBack()
        } else {
            showExitDialog()
        }
    }

    override fun onDestroy() {
        fileChooser?.onReceiveValue(null)
        mainHandler.removeCallbacksAndMessages(null)
        if (::web.isInitialized) {
            web.stopLoading()
            web.destroy()
        }
        try {
            val manager = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
            networkCallback?.let { manager.unregisterNetworkCallback(it) }
        } catch (_: Exception) { }
        super.onDestroy()
    }
}
