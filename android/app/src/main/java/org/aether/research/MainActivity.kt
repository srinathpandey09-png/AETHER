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
import android.widget.PopupMenu
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private val host = "aether-tm1n.onrender.com"
    private val bg = Color.rgb(7, 16, 31)
    private val panel = Color.rgb(13, 28, 46)
    private val accent = Color.rgb(112, 220, 225)
    private val muted = Color.rgb(157, 177, 195)
    private lateinit var web: WebView
    private lateinit var progress: ProgressBar
    private lateinit var offline: LinearLayout
    private var chooser: ValueCallback<Array<Uri>>? = null
    private val fileRequest = 4101
    private var currentPath = "/"

    private fun dp(value: Int) = (value * resources.displayMetrics.density + 0.5f).toInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = bg
        window.navigationBarColor = bg
        window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = 0

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(bg)
            fitsSystemWindows = true
        }
        setContentView(root)
        buildHeader(root)

        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            progressTintList = android.content.res.ColorStateList.valueOf(accent)
            indeterminateTintList = android.content.res.ColorStateList.valueOf(accent)
        }
        root.addView(progress, LinearLayout.LayoutParams(-1, dp(2)))

        val content = FrameLayout(this)
        root.addView(content, LinearLayout.LayoutParams(-1, 0, 1f))
        web = WebView(this).apply {
            setBackgroundColor(bg)
            overScrollMode = View.OVER_SCROLL_NEVER
        }
        content.addView(web, FrameLayout.LayoutParams(-1, -1))
        configureWebView()

        offline = buildOfflinePanel()
        offline.visibility = View.GONE
        content.addView(offline, FrameLayout.LayoutParams(-1, -1))
        buildBottomNavigation(root)

        if (savedInstanceState != null) web.restoreState(savedInstanceState)
        else {
            val requested = intent.getStringExtra("open_path")
            web.loadUrl(if (requested.isNullOrBlank()) "https://$host/" else internalUrl(requested))
        }
    }

    private fun buildHeader(root: LinearLayout) {
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(16), 0, dp(12), 0)
            setBackgroundColor(bg)
        }
        root.addView(header, LinearLayout.LayoutParams(-1, dp(66)))
        val emblem = TextView(this).apply {
            text = "✧"
            gravity = Gravity.CENTER
            textSize = 31f
            setTextColor(accent)
            typeface = Typeface.create("serif", Typeface.NORMAL)
            background = rounded(panel, dp(15), Color.rgb(37, 77, 91))
        }
        header.addView(emblem, LinearLayout.LayoutParams(dp(43), dp(43)))
        val brand = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(11), 0, 0, 0)
        }
        header.addView(brand, LinearLayout.LayoutParams(0, -2, 1f))
        brand.addView(TextView(this).apply {
            text = "AETHER"
            textSize = 21f
            letterSpacing = 0.17f
            setTextColor(Color.WHITE)
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
        })
        brand.addView(TextView(this).apply {
            text = "RESEARCH  ·  OBSERVE  ·  DISCOVER"
            textSize = 8f
            letterSpacing = 0.12f
            setTextColor(muted)
        })
        val menu = TextView(this).apply {
            text = "⋮"
            textSize = 29f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            contentDescription = "Open AETHER menu"
        }
        header.addView(menu, LinearLayout.LayoutParams(dp(42), dp(48)))
        menu.setOnClickListener { showMenu(menu) }
    }

    private fun rounded(color: Int, radius: Int, stroke: Int): GradientDrawable =
        GradientDrawable().apply {
            setColor(color)
            cornerRadius = radius.toFloat()
            setStroke(dp(1), stroke)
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
            userAgentString = userAgentString + " AETHERAndroidApp/1.1"
        }
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val uri = request.url
                if (uri.scheme == "https" && uri.host.equals(host, true)) return false
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, uri))
                } catch (_: ActivityNotFoundException) {
                    Toast.makeText(this@MainActivity, "No app can open this link.", Toast.LENGTH_SHORT).show()
                }
                return true
            }
            override fun onPageStarted(view: WebView, url: String, favicon: android.graphics.Bitmap?) {
                progress.visibility = View.VISIBLE
                progress.progress = 8
                offline.visibility = View.GONE
            }
            override fun onPageFinished(view: WebView, url: String) {
                progress.visibility = View.GONE
                val uri = Uri.parse(url)
                currentPath = uri.path?.ifBlank { "/" } ?: "/"
                updateNavigation()
            }
            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) {
                    progress.visibility = View.GONE
                    offline.visibility = View.VISIBLE
                }
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView, newProgress: Int) {
                progress.progress = newProgress
                progress.visibility = if (newProgress >= 100) View.GONE else View.VISIBLE
            }
            override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                chooser?.onReceiveValue(null)
                chooser = callback
                return try {
                    startActivityForResult(params.createIntent(), fileRequest)
                    true
                } catch (_: ActivityNotFoundException) {
                    chooser = null
                    false
                }
            }
        }
    }

    private fun buildOfflinePanel(): LinearLayout {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(28), dp(24), dp(28), dp(24))
            setBackgroundColor(bg)
        }
        box.addView(TextView(this).apply {
            text = "✧"
            gravity = Gravity.CENTER
            textSize = 52f
            setTextColor(accent)
        })
        box.addView(TextView(this).apply {
            text = "A CONNECTION AWAY"
            textSize = 10f
            letterSpacing = 0.2f
            setTextColor(accent)
            gravity = Gravity.CENTER
        })
        box.addView(TextView(this).apply {
            text = "The world of discovery\nis waiting."
            textSize = 25f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            typeface = Typeface.create("serif", Typeface.NORMAL)
            setPadding(0, dp(12), 0, dp(10))
        })
        box.addView(TextView(this).apply {
            text = "AETHER needs an internet connection to load the latest research and observations. Please reconnect and try again."
            textSize = 13f
            gravity = Gravity.CENTER
            setTextColor(muted)
            setPadding(0, 0, 0, dp(22))
        })
        box.addView(TextView(this).apply {
            text = "TRY AGAIN   ↗"
            textSize = 12f
            letterSpacing = 0.08f
            gravity = Gravity.CENTER
            setTextColor(bg)
            setPadding(dp(27), dp(14), dp(27), dp(14))
            background = rounded(accent, dp(28), accent)
            setOnClickListener {
                offline.visibility = View.GONE
                web.reload()
            }
        })
        return box
    }

    private fun showMenu(anchor: View) {
        val popup = PopupMenu(this, anchor)
        val routes = listOf(
            "About AETHER" to "/about",
            "Discover research" to "/discover",
            "Observations" to "/observations",
            "My work" to "/my-work",
            "My profile" to "/profile",
            "Settings" to "/settings",
            "Sign in" to "/login",
            "Create account" to "/register",
            "Administration" to "/admin"
        )
        routes.forEachIndexed { index, item -> popup.menu.add(0, index, index, item.first) }
        popup.setOnMenuItemClickListener { item ->
            navigate(routes[item.itemId].second)
            true
        }
        popup.show()
    }

    private val navItems = listOf(
        Triple("⌂", "Home", "/"),
        Triple("⌕", "Discover", "/discover"),
        Triple("◎", "Observe", "/observations"),
        Triple("▤", "My Work", "/my-work"),
        Triple("◉", "Profile", "/profile")
    )
    private val navViews = mutableListOf<TextView>()

    private fun buildBottomNavigation(root: LinearLayout) {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(dp(4), dp(5), dp(4), dp(5))
            setBackgroundColor(panel)
            elevation = dp(10).toFloat()
        }
        root.addView(bar, LinearLayout.LayoutParams(-1, dp(62)))
        navItems.forEach { item ->
            val cell = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER
                isClickable = true
                isFocusable = true
                setPadding(0, dp(3), 0, dp(2))
            }
            val label = TextView(this).apply {
                text = item.first + "\n" + item.second
                gravity = Gravity.CENTER
                textSize = 9f
                setTextColor(muted)
                typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            }
            cell.addView(label, LinearLayout.LayoutParams(-1, -1))
            bar.addView(cell, LinearLayout.LayoutParams(0, -1, 1f))
            navViews.add(label)
            cell.setOnClickListener { navigate(item.third) }
        }
        updateNavigation()
    }

    private fun updateNavigation() {
        if (!::web.isInitialized) return
        navViews.forEachIndexed { index, label ->
            val selected = when (index) {
                0 -> currentPath == "/"
                1 -> currentPath.startsWith("/discover") || currentPath.startsWith("/investigation")
                2 -> currentPath.startsWith("/observations") || currentPath.startsWith("/observe")
                3 -> currentPath.startsWith("/my-work") || currentPath.startsWith("/investigation/new")
                else -> currentPath.startsWith("/profile") || currentPath.startsWith("/settings") || currentPath.startsWith("/u/")
            }
            label.setTextColor(if (selected) accent else muted)
        }
    }

    private fun navigate(path: String) {
        val url = internalUrl(path)
        if (url != web.url) web.loadUrl(url)
    }

    private fun internalUrl(path: String): String {
        val clean = if (path.startsWith("/")) path else "/$path"
        return "https://$host$clean"
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == fileRequest) {
            val result = if (resultCode == RESULT_OK) WebChromeClient.FileChooserParams.parseResult(resultCode, data) else null
            chooser?.onReceiveValue(result)
            chooser = null
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        if (::web.isInitialized) web.saveState(outState)
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (::web.isInitialized && web.canGoBack()) web.goBack()
        else AlertDialog.Builder(this)
            .setTitle("Leave AETHER?")
            .setMessage("Are you sure you want to exit AETHER?")
            .setNegativeButton("Stay", null)
            .setPositiveButton("Exit") { _, _ -> finish() }
            .show()
    }

    override fun onDestroy() {
        chooser?.onReceiveValue(null)
        if (::web.isInitialized) {
            web.stopLoading()
            web.destroy()
        }
        super.onDestroy()
    }
}
