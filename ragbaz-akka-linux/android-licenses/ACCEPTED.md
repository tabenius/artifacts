# Android SDK licence acceptance

`android-sdk-license` records acceptance of the Android Software Development
Kit License Agreement (https://developer.android.com/studio/terms) in the
format the SDK itself writes: the SHA-1 of the accepted licence text.

- Accepted by: Tobias Abenius, for RAGBAZ builds of ragbaz-akka.
- Date: 2026-12-01.
- Observed with: cmdline-tools 23.0 (build 16111833), which writes this same
  hash when it installs platform-tools; the image uses cmdline-tools 19.0
  (build 13114758), which honours it.

The `android` image target copies this directory to `$ANDROID_HOME/licenses`
and installs packages with standard input closed. A package whose licence text
differs (a new hash) therefore fails to install instead of being accepted
silently; review the new text, then add its hash here.
