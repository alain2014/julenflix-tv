package org.jellyfin.androidtv.auth.store

import android.content.Context
import androidx.core.content.edit
import java.security.MessageDigest
import java.util.UUID

/**
 * Optional PIN per profile, asked when choosing it in the profile picker. The PIN is only stored on this device and only guards this
 * app, the Jellyfin password of the user is not affected.
 */
class ProfilePinStore(context: Context) {
	companion object {
		const val PIN_LENGTH = 4
	}

	private val preferences = context.getSharedPreferences("profile_pins", Context.MODE_PRIVATE)

	fun hasPin(userId: UUID) = preferences.contains(userId.toString())

	fun checkPin(userId: UUID, pin: String) = preferences.getString(userId.toString(), null) == hash(userId, pin)

	fun setPin(userId: UUID, pin: String) = preferences.edit { putString(userId.toString(), hash(userId, pin)) }

	fun removePin(userId: UUID) = preferences.edit { remove(userId.toString()) }

	private fun hash(userId: UUID, pin: String) = MessageDigest.getInstance("SHA-256")
		.digest("$userId:$pin".toByteArray())
		.joinToString("") { "%02x".format(it) }
}
