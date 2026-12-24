[app]
title = Smart OSM Auto Report
package.name = smartosm
package.domain = com.smartosm
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 1.0.0
requirements = python3,kivy,requests,urllib3,certifi,chardet,idna
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/splash.png
android.presplash_color = #0d0d0d

[buildozer]
log_level = 2
warn_on_root = 0
