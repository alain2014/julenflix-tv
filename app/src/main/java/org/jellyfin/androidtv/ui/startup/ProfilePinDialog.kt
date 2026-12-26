package org.jellyfin.androidtv.ui.startup

import android.view.KeyEvent
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.focusGroup
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.res.vectorResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import org.jellyfin.androidtv.R
import org.jellyfin.androidtv.auth.model.User
import org.jellyfin.androidtv.auth.store.ProfilePinStore
import org.jellyfin.androidtv.ui.base.Icon
import org.jellyfin.androidtv.ui.base.JellyfinTheme
import org.jellyfin.androidtv.ui.base.LocalTextStyle
import org.jellyfin.androidtv.ui.base.Text
import org.jellyfin.androidtv.ui.base.button.Button
import org.jellyfin.androidtv.ui.base.button.ButtonDefaults
import org.jellyfin.androidtv.ui.base.dialog.DialogBase
import kotlin.time.Duration.Companion.milliseconds

/**
 * Ask for the PIN of the [user], or let them choose a new one when [create] is set. The [onSuccess] callback is invoked after entering the
 * right PIN or after storing the new one.
 */
data class ProfilePinRequest(
	val user: User,
	val create: Boolean,
	val onSuccess: () -> Unit,
)

@Composable
fun ProfilePinDialog(
	request: ProfilePinRequest?,
	profilePinStore: ProfilePinStore,
	onDismissRequest: () -> Unit,
) {
	// Keep showing the last request while the dialog fades out
	var lastRequest by remember { mutableStateOf(request) }
	if (request != null && request !== lastRequest) lastRequest = request

	DialogBase(
		visible = request != null,
		onDismissRequest = onDismissRequest,
		scrimColor = Color.Black.copy(alpha = 0.96f),
	) {
		lastRequest?.let { currentRequest ->
			key(currentRequest) {
				ProfilePinContent(
					request = currentRequest,
					profilePinStore = profilePinStore,
					onDone = {
						onDismissRequest()
						currentRequest.onSuccess()
					}
				)
			}
		}
	}
}

@Composable
private fun ProfilePinContent(
	request: ProfilePinRequest,
	profilePinStore: ProfilePinStore,
	onDone: () -> Unit,
) {
	var pin by remember { mutableStateOf("") }
	var firstPin by remember { mutableStateOf<String?>(null) }
	var error by remember { mutableStateOf<Int?>(null) }

	val focusRequester = remember { FocusRequester() }
	LaunchedEffect(focusRequester) { focusRequester.requestFocus() }

	fun append(digit: Int) {
		if (pin.length >= ProfilePinStore.PIN_LENGTH) return
		error = null
		pin += digit
	}

	LaunchedEffect(pin) {
		if (pin.length < ProfilePinStore.PIN_LENGTH) return@LaunchedEffect

		// Give the last dot some time to show up
		delay(200.milliseconds)

		when {
			!request.create && profilePinStore.checkPin(request.user.id, pin) -> {
				onDone()
				return@LaunchedEffect
			}

			!request.create -> error = R.string.pin_wrong
			firstPin == null -> firstPin = pin
			firstPin == pin -> {
				profilePinStore.setPin(request.user.id, pin)
				onDone()
				return@LaunchedEffect
			}

			else -> {
				firstPin = null
				error = R.string.pin_mismatch
			}
		}

		pin = ""
	}

	Column(
		horizontalAlignment = Alignment.CenterHorizontally,
		modifier = Modifier.onPreviewKeyEvent { event ->
			// Remotes with number keys can be used too
			val digit = when (val keyCode = event.nativeKeyEvent.keyCode) {
				in KeyEvent.KEYCODE_0..KeyEvent.KEYCODE_9 -> keyCode - KeyEvent.KEYCODE_0
				in KeyEvent.KEYCODE_NUMPAD_0..KeyEvent.KEYCODE_NUMPAD_9 -> keyCode - KeyEvent.KEYCODE_NUMPAD_0
				else -> return@onPreviewKeyEvent false
			}

			if (event.type == KeyEventType.KeyDown) append(digit)
			true
		}
	) {
		Text(
			text = when {
				!request.create -> stringResource(R.string.pin_enter, request.user.name)
				firstPin == null -> stringResource(R.string.pin_choose, request.user.name)
				else -> stringResource(R.string.pin_repeat)
			},
			style = LocalTextStyle.current.copy(fontSize = 26.sp, color = Color.White, textAlign = TextAlign.Center),
		)

		Spacer(Modifier.height(20.dp))

		Row(horizontalArrangement = Arrangement.spacedBy(18.dp)) {
			repeat(ProfilePinStore.PIN_LENGTH) { index ->
				Box(
					modifier = Modifier
						.size(18.dp)
						.border(2.dp, JellyfinTheme.colorScheme.focusBorder, CircleShape)
						.background(if (index < pin.length) JellyfinTheme.colorScheme.focusBorder else Color.Transparent, CircleShape)
				)
			}
		}

		// Always takes up space so the buttons don't move
		Text(
			text = error?.let { stringResource(it) }.orEmpty(),
			style = LocalTextStyle.current.copy(fontSize = 16.sp, color = JellyfinTheme.colorScheme.recording, textAlign = TextAlign.Center),
			modifier = Modifier.padding(vertical = 12.dp),
		)

		Column(
			verticalArrangement = Arrangement.spacedBy(10.dp),
			modifier = Modifier
				.focusRequester(focusRequester)
				.focusGroup(),
		) {
			for (row in listOf(1..3, 4..6, 7..9)) {
				Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
					for (digit in row) DigitButton(digit, ::append)
				}
			}

			Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
				Spacer(Modifier.size(PIN_BUTTON_SIZE))
				DigitButton(0, ::append)
				PinButton(onClick = { pin = pin.dropLast(1) }) {
					Icon(
						imageVector = ImageVector.vectorResource(R.drawable.ic_backspace),
						contentDescription = stringResource(R.string.pin_erase),
						modifier = Modifier.size(22.dp),
					)
				}
			}
		}
	}
}

private val PIN_BUTTON_SIZE = 56.dp

@Composable
private fun DigitButton(digit: Int, onDigit: (Int) -> Unit) = PinButton(onClick = { onDigit(digit) }) {
	Text(
		text = digit.toString(),
		style = LocalTextStyle.current.copy(fontSize = 22.sp),
	)
}

@Composable
private fun PinButton(onClick: () -> Unit, content: @Composable () -> Unit) = Button(
	onClick = onClick,
	shape = RoundedCornerShape(16.dp),
	colors = ButtonDefaults.colors(
		focusedContainerColor = JellyfinTheme.colorScheme.focusBorder,
		focusedContentColor = JellyfinTheme.colorScheme.onBadge,
	),
	contentPadding = PaddingValues(0.dp),
	modifier = Modifier.size(PIN_BUTTON_SIZE),
) {
	Box(contentAlignment = Alignment.Center, modifier = Modifier.size(PIN_BUTTON_SIZE)) { content() }
}
