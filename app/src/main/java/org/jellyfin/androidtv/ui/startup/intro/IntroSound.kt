package org.jellyfin.androidtv.ui.startup.intro

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool
import android.os.Handler
import android.os.Looper
import kotlinx.coroutines.CompletableDeferred
import org.jellyfin.androidtv.R
import timber.log.Timber
import kotlin.time.Duration.Companion.seconds

/**
 * Sound of the opening animation. The hits in the sound match the timings in [IntroTimings], both have to be changed
 * together. The sound is generated with branding/intro_sonido.py and it's a WAV file so it loads without a decoder.
 */
internal class IntroSound(context: Context) {
	companion object {
		private val LENGTH = 4.seconds
	}

	private val loaded = CompletableDeferred<Boolean>()
	private var streamId = 0

	private val soundPool = SoundPool.Builder()
		.setMaxStreams(1)
		.setAudioAttributes(
			AudioAttributes.Builder()
				.setUsage(AudioAttributes.USAGE_MEDIA)
				.setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
				.build()
		)
		.build()
		.apply {
			setOnLoadCompleteListener { _, _, status ->
				if (status != 0) Timber.w("Unable to load the intro sound (status=$status)")
				loaded.complete(status == 0)
			}
		}

	private val soundId = soundPool.load(context.applicationContext, R.raw.intro, 1)

	suspend fun awaitLoaded() = loaded.await()

	fun play() {
		streamId = soundPool.play(soundId, 1f, 1f, 1, 0, 1f)
		Timber.i("Playing the intro sound (stream=$streamId)")
	}

	fun stop() = soundPool.stop(streamId)

	/**
	 * Release after the sound has faded out, because it lasts longer than the animation.
	 */
	fun releaseWhenFinished() {
		Handler(Looper.getMainLooper()).postDelayed(soundPool::release, LENGTH.inWholeMilliseconds)
	}
}
