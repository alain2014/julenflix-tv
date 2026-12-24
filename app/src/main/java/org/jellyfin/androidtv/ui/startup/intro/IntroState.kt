package org.jellyfin.androidtv.ui.startup.intro

import android.os.SystemClock
import android.view.KeyEvent
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CompletableDeferred
import kotlin.time.Duration.Companion.minutes

/**
 * State of the opening animation. The animation stops at the complete logo until [contentReady] is set, and then goes
 * through the play symbol to reveal what is behind it.
 */
class IntroState {
	companion object {
		private val REPLAY_AFTER = 30.minutes

		private var lastPlayed: Long? = null
		private var handedOver: IntroState? = null

		/**
		 * Whether enough time has passed since the last time the animation was shown, so it is not repeated each time the
		 * user returns to the app.
		 */
		fun shouldPlay(): Boolean {
			val last = lastPlayed ?: return true
			return SystemClock.elapsedRealtime() - last > REPLAY_AFTER.inWholeMilliseconds
		}

		/**
		 * Get the animation another activity left at the complete logo, to finish it on top of the current activity.
		 */
		fun takeHandedOver(): IntroState? = handedOver.also { handedOver = null }
	}

	/**
	 * Position in the animation in seconds.
	 */
	var time by mutableFloatStateOf(0f)
		internal set

	/**
	 * Set when the screen behind the animation can be shown.
	 */
	var contentReady by mutableStateOf(false)

	internal var skipped by mutableStateOf(false)
		private set

	private var backAllowed = false
	private val logoShown = CompletableDeferred<Unit>()

	fun onStarted() {
		lastPlayed = SystemClock.elapsedRealtime()
	}

	/**
	 * Leave the animation at the complete logo for the next activity.
	 */
	fun handOver() {
		handedOver = this
	}

	/**
	 * Any button skips the animation without reaching the screen behind it. The volume always works, and so does the back
	 * button once the animation is skipped, to be able to leave when the content takes too long.
	 */
	fun onKeyEvent(event: KeyEvent): Boolean = when (event.keyCode) {
		KeyEvent.KEYCODE_VOLUME_UP,
		KeyEvent.KEYCODE_VOLUME_DOWN,
		KeyEvent.KEYCODE_VOLUME_MUTE -> false

		else -> if (event.keyCode == KeyEvent.KEYCODE_BACK && backAllowed) {
			false
		} else {
			if (event.action == KeyEvent.ACTION_DOWN) skipped = true
			if (event.action == KeyEvent.ACTION_UP && skipped) backAllowed = true
			true
		}
	}

	internal fun onLogoShown() {
		logoShown.complete(Unit)
	}

	/**
	 * Suspends until the logo is complete.
	 */
	suspend fun awaitLogoShown() = logoShown.await()
}
