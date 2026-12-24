package org.jellyfin.androidtv.ui.startup.intro

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.colorResource
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeoutOrNull
import org.jellyfin.androidtv.R
import timber.log.Timber
import kotlin.math.PI
import kotlin.math.exp
import kotlin.math.pow
import kotlin.math.sin
import kotlin.time.Duration.Companion.milliseconds

/**
 * Moments of the animation in seconds.
 */
internal object IntroTimings {
	/** The J and the N start moving. */
	const val START = 0.10f

	/** The J and the N collide: first hit of the sound. */
	const val COLLISION = 0.45f

	/** The ampersand has pushed them apart: second hit of the sound. */
	const val LOGO = 0.80f

	/** The play symbol lights up. */
	const val PLAY = 1.40f

	/** The camera starts going through the play symbol. */
	const val ZOOM = 1.95f
	const val END = 2.70f
}

private val YELLOW = Color(0xFFFFC107)

// Longest wait for the screen behind the animation before starting, loading it later could cause stutters
private val CONTENT_TIMEOUT = 600.milliseconds
private val SOUND_TIMEOUT = 1500.milliseconds

private const val NANOS_PER_SECOND = 1_000_000_000f

/**
 * Opening animation: the J and the N collide, the ampersand appears between them and the camera goes through its play
 * symbol to the screen behind.
 */
@Composable
fun IntroScreen(
	state: IntroState,
	onFinished: () -> Unit,
) {
	val context = LocalContext.current
	val logo = remember { IntroLogo() }
	val background = colorResource(R.color.julenflix_background)

	LaunchedEffect(state) {
		// Started in another activity
		if (state.time >= IntroTimings.ZOOM) {
			snapshotFlow { state.contentReady || state.skipped }.first { it }
			playZoom(state)
			onFinished()
			return@LaunchedEffect
		}

		val sound = IntroSound(context)
		try {
			val soundLoaded = withTimeoutOrNull(SOUND_TIMEOUT) { sound.awaitLoaded() }
			if (soundLoaded == null) Timber.w("The intro sound took too long to load")
			withTimeoutOrNull(CONTENT_TIMEOUT) { snapshotFlow { state.contentReady }.first { it } }

			state.onStarted()
			if (soundLoaded == true && !state.skipped) sound.play()
			playUntilLogo(state)
			if (state.skipped) sound.stop()

			state.onLogoShown()
			snapshotFlow { state.contentReady }.first { it }
			playZoom(state)
			onFinished()
		} finally {
			sound.releaseWhenFinished()
		}
	}

	// The time is only read while drawing, so the frames don't cause recompositions
	Canvas(modifier = Modifier.fillMaxSize()) {
		drawIntro(logo, background, state.time)
	}
}

private suspend fun playUntilLogo(state: IntroState) {
	val start = withFrameNanos { it }
	while (state.time < IntroTimings.ZOOM && !state.skipped) {
		withFrameNanos { now -> state.time = ((now - start) / NANOS_PER_SECOND).coerceAtMost(IntroTimings.ZOOM) }
	}
	state.time = IntroTimings.ZOOM
}

private suspend fun playZoom(state: IntroState) {
	val start = withFrameNanos { it }
	while (state.time < IntroTimings.END) {
		withFrameNanos { now -> state.time = IntroTimings.ZOOM + (now - start) / NANOS_PER_SECOND }
	}
}

private fun progress(time: Float, from: Float, to: Float) = ((time - from) / (to - from)).coerceIn(0f, 1f)
private fun lerp(from: Float, to: Float, amount: Float) = from + (to - from) * amount

private fun overshoot(amount: Float): Float {
	val tension = 2.2f
	val x = amount - 1f
	return 1f + (tension + 1f) * x * x * x + tension * x * x
}

private fun DrawScope.drawIntro(logo: IntroLogo, background: Color, time: Float) {
	val zoom = progress(time, IntroTimings.ZOOM, IntroTimings.END)

	drawRect(background, alpha = 1f - progress(zoom, 0.15f, 0.55f))
	drawGlow(time, zoom)
	drawRing(time)
	drawLogo(logo, time, zoom)
}

private fun DrawScope.drawGlow(time: Float, zoom: Float) {
	if (time < IntroTimings.LOGO) return

	val sinceLogo = time - IntroTimings.LOGO
	val flash = exp(-sinceLogo * 2.6f) * 0.55f
	val rest = 0.10f * progress(sinceLogo, 0f, 0.3f)
	val alpha = (flash + rest) * (1f - progress(zoom, 0f, 0.5f))
	if (alpha <= 0f) return

	drawRect(
		Brush.radialGradient(
			0f to YELLOW.copy(alpha = alpha * 0.75f),
			0.45f to YELLOW.copy(alpha = alpha * 0.22f),
			1f to YELLOW.copy(alpha = 0f),
			center = center,
			radius = size.height * 0.95f,
		)
	)
}

private fun DrawScope.drawRing(time: Float) {
	val ring = progress(time, IntroTimings.LOGO, IntroTimings.LOGO + 0.6f)
	if (ring <= 0f || ring >= 1f) return

	val eased = 1f - (1f - ring).pow(3)
	drawCircle(
		color = YELLOW,
		alpha = 0.55f * (1f - ring),
		radius = size.height * lerp(0.14f, 0.97f, eased),
		style = Stroke(width = size.height * lerp(0.024f, 0.001f, eased)),
	)
}

private fun DrawScope.drawLogo(logo: IntroLogo, time: Float, zoom: Float) {
	if (time <= IntroTimings.START) return

	// Center of the play symbol, where the camera goes through
	val focus = Offset(462f, 583f)
	val logoCenter = Offset(IntroLogo.CENTER, IntroLogo.CENTER)

	val sinceLogo = time - IntroTimings.LOGO
	val punch = if (sinceLogo < 0f) 0f else 0.07f * exp(-sinceLogo * 9f)
	val drift = 0.035f * progress(time, IntroTimings.LOGO, IntroTimings.ZOOM)
	val baseScale = size.height / IntroLogo.SIZE * (1f + punch + drift)
	val cameraScale = baseScale * 75f.pow(zoom.pow(1.6f))

	val eased = zoom * zoom * (3f - 2f * zoom)
	val centering = (eased * 2.2f).coerceAtMost(1f)
	val focusOnScreen = center + (focus - logoCenter) * baseScale * (1f - centering)

	// The letters meet where the ampersand appears afterwards, and it pushes them to their place
	val approach = progress(time, IntroTimings.START, IntroTimings.COLLISION).pow(2)
	val open = when {
		time < IntroTimings.COLLISION + 0.05f -> 0f
		else -> overshoot(progress(time, IntroTimings.COLLISION + 0.05f, IntroTimings.LOGO + 0.12f))
	}
	val squash = 0.16f * sin(PI.toFloat() * progress(time, IntroTimings.COLLISION - 0.02f, IntroTimings.COLLISION + 0.14f))

	withTransform({
		translate(focusOnScreen.x, focusOnScreen.y)
		scale(cameraScale, cameraScale, Offset.Zero)
		translate(-focus.x, -focus.y)
	}) {
		withTransform({
			translate(left = lerp(-900f, 160f, approach) * (1f - open))
			scale(1f - squash, 1f + squash, Offset(335f, IntroLogo.CENTER))
		}) { drawPath(logo.letterJ, YELLOW) }

		withTransform({
			translate(left = lerp(1000f, -150f, approach) * (1f - open))
			scale(1f - squash, 1f + squash, Offset(645f, IntroLogo.CENTER))
		}) { drawPath(logo.letterN, YELLOW) }

		if (open > 0f) withTransform({
			val pivot = Offset(490f, IntroLogo.CENTER)
			scale(open, open, pivot)
			rotate((open - 1f) * 28f, pivot)
		}) {
			drawPath(logo.ampersand, YELLOW)

			val lit = progress(time, IntroTimings.PLAY, IntroTimings.PLAY + 0.12f) * (1f - progress(zoom, 0f, 0.35f))
			val pulse = 1f + 0.28f * sin(PI.toFloat() * progress(time, IntroTimings.PLAY, IntroTimings.PLAY + 0.28f))
			if (lit > 0f) withTransform({ scale(pulse, pulse, focus) }) {
				drawPath(logo.play, Color.White, alpha = lit)
			}
		}
	}
}
