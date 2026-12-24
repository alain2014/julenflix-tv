package org.jellyfin.androidtv.ui.background

import android.graphics.drawable.ColorDrawable
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.colorResource
import androidx.compose.ui.unit.dp
import androidx.core.graphics.drawable.toBitmap
import org.jellyfin.androidtv.R
import org.jellyfin.androidtv.data.service.BackgroundService
import org.koin.compose.koinInject

@Composable
private fun AppThemeBackground() {
	val context = LocalContext.current
	val themeBackground = remember(context.theme) {
		val attributes = context.theme.obtainStyledAttributes(intArrayOf(R.attr.defaultBackground))
		val drawable = attributes.getDrawable(0)
		attributes.recycle()

		if (drawable is ColorDrawable) drawable.toBitmap(1, 1).asImageBitmap()
		else drawable?.toBitmap()?.asImageBitmap()
	}

	if (themeBackground != null) {
		Image(
			bitmap = themeBackground,
			contentDescription = null,
			alignment = Alignment.Center,
			contentScale = ContentScale.Crop,
			modifier = Modifier.fillMaxSize()
		)
	} else {
		Box(
			modifier = Modifier
				.fillMaxSize()
				.background(Color.Black)
		)
	}
}

/**
 * Darkens the left and bottom side of the background so text and rows stay readable on top of a highlighted background.
 */
@Composable
private fun HighlightScrim() {
	val color = colorResource(R.color.not_quite_black)

	Box(
		modifier = Modifier
			.fillMaxSize()
			.background(
				Brush.horizontalGradient(
					0f to color.copy(alpha = 0.9f),
					0.35f to color.copy(alpha = 0.65f),
					0.75f to color.copy(alpha = 0f),
				)
			)
			.background(
				Brush.verticalGradient(
					0f to color.copy(alpha = 0.6f),
					0.2f to color.copy(alpha = 0f),
					0.45f to color.copy(alpha = 0f),
					0.8f to color.copy(alpha = 0.9f),
					1f to color,
				)
			)
	)
}

@Composable
fun AppBackground() {
	val backgroundService = koinInject<BackgroundService>()
	val currentBackground by backgroundService.currentBackground.collectAsState()
	val blurBackground by backgroundService.blurBackground.collectAsState()
	val highlight by backgroundService.highlight.collectAsState()
	val enabled by backgroundService.enabled.collectAsState()

	val filterColor by animateColorAsState(
		targetValue = colorResource(R.color.background_filter).let { color -> if (highlight) color.copy(alpha = 0f) else color },
		animationSpec = tween(durationMillis = BackgroundService.TRANSITION_DURATION.inWholeMilliseconds.toInt() / 2),
		label = "BackgroundFilter",
	)

	if (enabled) {
		AnimatedContent(
			targetState = currentBackground,
			transitionSpec = {
				val duration = (BackgroundService.TRANSITION_DURATION.inWholeMilliseconds / 2).toInt()
				fadeIn(tween(durationMillis = duration)) togetherWith fadeOut(snap(delayMillis = duration))
			},
			label = "BackgroundTransition",
		) { background ->
			if (background != null) {
				Image(
					bitmap = background,
					contentDescription = null,
					alignment = Alignment.Center,
					contentScale = ContentScale.Crop,
					colorFilter = ColorFilter.tint(filterColor, BlendMode.SrcAtop),
					modifier = Modifier
						.fillMaxSize()
						.then(if (blurBackground) Modifier.blur(10.dp) else Modifier)
				)
			} else {
				AppThemeBackground()
			}
		}

		if (highlight && currentBackground != null) HighlightScrim()
	}
}
