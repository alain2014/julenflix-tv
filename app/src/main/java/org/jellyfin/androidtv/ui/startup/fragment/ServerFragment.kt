package org.jellyfin.androidtv.ui.startup.fragment

import android.content.Context
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Toast
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.constraintlayout.widget.ConstraintLayout
import androidx.core.view.children
import androidx.core.view.isGone
import androidx.core.view.isInvisible
import androidx.core.view.isVisible
import androidx.core.view.updateLayoutParams
import androidx.fragment.app.Fragment
import androidx.fragment.app.add
import androidx.fragment.app.commit
import androidx.fragment.app.replace
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.flowWithLifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.recyclerview.widget.RecyclerView
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.launch
import org.jellyfin.androidtv.R
import org.jellyfin.androidtv.auth.model.ApiClientErrorLoginState
import org.jellyfin.androidtv.auth.model.AuthenticatedState
import org.jellyfin.androidtv.auth.model.AuthenticatingState
import org.jellyfin.androidtv.auth.model.PrivateUser
import org.jellyfin.androidtv.auth.model.RequireSignInState
import org.jellyfin.androidtv.auth.model.Server
import org.jellyfin.androidtv.auth.model.ServerUnavailableState
import org.jellyfin.androidtv.auth.model.ServerVersionNotSupported
import org.jellyfin.androidtv.auth.model.User
import org.jellyfin.androidtv.auth.repository.AuthenticationRepository
import org.jellyfin.androidtv.auth.repository.ServerRepository
import org.jellyfin.androidtv.auth.repository.ServerUserRepository
import org.jellyfin.androidtv.auth.store.ProfilePinStore
import org.jellyfin.androidtv.data.service.BackgroundService
import org.jellyfin.androidtv.databinding.FragmentServerBinding
import org.jellyfin.androidtv.ui.ServerButtonView
import org.jellyfin.androidtv.ui.base.JellyfinTheme
import org.jellyfin.androidtv.ui.card.UserCardView
import org.jellyfin.androidtv.ui.startup.ProfilePinDialog
import org.jellyfin.androidtv.ui.startup.ProfilePinRequest
import org.jellyfin.androidtv.ui.startup.StartupViewModel
import org.jellyfin.androidtv.util.ListAdapter
import org.jellyfin.androidtv.util.MarkdownRenderer
import org.jellyfin.androidtv.util.createBundle
import org.jellyfin.sdk.model.serializer.toUUIDOrNull
import org.koin.android.ext.android.inject
import org.koin.androidx.viewmodel.ext.android.activityViewModel

class ServerFragment : Fragment() {
	companion object {
		const val ARG_SERVER_ID = "server_id"
		private const val ACTIONS_FADE_DURATION = 150L
		private const val ACTIONS_HINT_ALPHA = 0.4f
	}

	private val startupViewModel: StartupViewModel by activityViewModel()
	private val markdownRenderer: MarkdownRenderer by inject()
	private val authenticationRepository: AuthenticationRepository by inject()
	private val serverUserRepository: ServerUserRepository by inject()
	private val backgroundService: BackgroundService by inject()
	private val profilePinStore: ProfilePinStore by inject()
	private var pinRequest by mutableStateOf<ProfilePinRequest?>(null)
	private var serverAvailable = true
	private var _binding: FragmentServerBinding? = null
	private val binding get() = _binding!!

	private val serverIdArgument get() = arguments?.getString(ARG_SERVER_ID)?.ifBlank { null }?.toUUIDOrNull()

	override fun onCreateView(inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?): View? {
		val server = serverIdArgument?.let(startupViewModel::getServer)

		if (server == null) {
			navigateFragment<SelectServerFragment>(keepToolbar = true, keepHistory = false)
			return null
		}

		_binding = FragmentServerBinding.inflate(inflater, container, false)
		serverAvailable = true

		val userAdapter = UserAdapter(
			requireContext(),
			server,
			startupViewModel,
			authenticationRepository,
			serverUserRepository,
			profilePinStore,
			requestPin = { request -> pinRequest = request },
		)
		fun signIn(user: User) {
			startupViewModel.authenticate(server, user).onEach { state ->
				when (state) {
					// Ignored states
					AuthenticatingState -> Unit
					AuthenticatedState -> Unit
					// Actions
					RequireSignInState -> navigateFragment<UserLoginFragment>(createBundle {
						putString(UserLoginFragment.ARG_SERVER_ID, server.id.toString())
						putString(UserLoginFragment.ARG_USERNAME, user.name)
					})
					// Errors
					ServerUnavailableState,
					is ApiClientErrorLoginState -> Toast.makeText(context, R.string.server_connection_failed, Toast.LENGTH_LONG).show()

					is ServerVersionNotSupported -> Toast.makeText(
						context,
						getString(
							R.string.server_issue_outdated_version,
							state.server.version,
							ServerRepository.recommendedServerVersion.toString()
						),
						Toast.LENGTH_LONG
					).show()
				}
			}.launchIn(lifecycleScope)
		}
		userAdapter.onItemPressed = { user ->
			if (profilePinStore.hasPin(user.id)) {
				pinRequest = ProfilePinRequest(user, create = false) { signIn(user) }
			} else {
				signIn(user)
			}
		}
		binding.users.adapter = userAdapter

		binding.pinDialog.setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed)
		binding.pinDialog.setContent {
			JellyfinTheme {
				ProfilePinDialog(
					request = pinRequest,
					profilePinStore = profilePinStore,
					onDismissRequest = { pinRequest = null },
				)
			}
		}

		startupViewModel.users
			.flowWithLifecycle(viewLifecycleOwner.lifecycle, Lifecycle.State.STARTED)
			.onEach { users ->
				userAdapter.items = users

				updateContent()

				// The grid view always fills its width, so limit it to the size of its items to keep them centered
				if (users.isNotEmpty()) {
					binding.users.updateLayoutParams<ConstraintLayout.LayoutParams> {
						matchConstraintMaxWidth = users.size * resources.getDimensionPixelSize(R.dimen.user_card_width)
					}
				}

				binding.root.requestFocus()
				updateActionsVisibility()
			}.launchIn(viewLifecycleOwner.lifecycleScope)

		startupViewModel.watchAvailability(server)
			.flowWithLifecycle(viewLifecycleOwner.lifecycle, Lifecycle.State.RESUMED)
			.onEach { available -> onAvailabilityChange(server, available) }
			.launchIn(viewLifecycleOwner.lifecycleScope)

		binding.addUserButton.setOnFocusChangeListener { _, _ -> updateActionsVisibility() }
		binding.serverButton.setOnFocusChangeListener { _, _ -> updateActionsVisibility() }

		startupViewModel.loadUsers(server)

		onServerChange(server)

		lifecycleScope.launch {
			lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
				val updated = startupViewModel.updateServer(server)
				if (updated) startupViewModel.getServer(server.id)?.let(::onServerChange)
			}
		}

		return binding.root
	}

	override fun onDestroyView() {
		super.onDestroyView()

		_binding = null
	}

	/**
	 * Show the users, or a message to turn on the server when it doesn't respond.
	 */
	private fun updateContent() {
		val hasUsers = startupViewModel.users.value.isNotEmpty()

		binding.title.setText(if (serverAvailable) R.string.who_is_watching else R.string.server_off_title)
		binding.users.isFocusable = hasUsers
		binding.users.isInvisible = !serverAvailable
		binding.noUsersWarning.isVisible = serverAvailable && !hasUsers
		binding.serverOffWarning.isVisible = !serverAvailable
	}

	private fun onAvailabilityChange(server: Server, available: Boolean) {
		if (available == serverAvailable) return
		serverAvailable = available

		// Move the focus between the users and the message, unless it's on one of the buttons
		val moveFocus = binding.users.hasFocus() || binding.serverOffWarning.isFocused
		updateContent()
		if (moveFocus) (if (available) binding.users else binding.serverOffWarning).requestFocus()
		updateActionsVisibility()

		if (available) {
			startupViewModel.loadUsers(server)
			binding.users.children.filterIsInstance<UserCardView>().forEach(UserCardView::reloadImage)
		}
	}

	/**
	 * Only show the add user and server buttons while one of them is focused (by pressing down from the users), or when there are no
	 * users to select. A small arrow is shown in their place otherwise. The buttons use alpha instead of visibility to stay focusable.
	 */
	private fun updateActionsVisibility() {
		val binding = _binding ?: return
		// Check the buttons themselves because the container still reports having focus when a button is losing it
		val focused = binding.addUserButton.isFocused || binding.serverButton.isFocused
		val visible = focused || startupViewModel.users.value.isEmpty()

		binding.actionsContainer.animate().alpha(if (visible) 1f else 0f).setDuration(ACTIONS_FADE_DURATION)
		binding.actionsHint.animate().alpha(if (visible) 0f else ACTIONS_HINT_ALPHA).setDuration(ACTIONS_FADE_DURATION)
	}

	private fun onServerChange(server: Server) {
		binding.loginDisclaimer.text = server.loginDisclaimer?.let { markdownRenderer.toMarkdownSpanned(it) }
		binding.loginDisclaimer.isVisible = !binding.loginDisclaimer.text.isNullOrBlank()

		binding.serverButton.apply {
			state = ServerButtonView.State.EDIT
			name = server.name
			address = server.address
			version = server.version
		}

		binding.addUserButton.setOnClickListener {
			navigateFragment<UserLoginFragment>(
				args = createBundle {
					putString(UserLoginFragment.ARG_SERVER_ID, server.id.toString())
					putString(UserLoginFragment.ARG_USERNAME, null)
				}
			)
		}

		binding.serverButton.setOnClickListener {
			navigateFragment<SelectServerFragment>(keepToolbar = true)
		}

		if (!server.versionSupported) {
			binding.notification.isVisible = true
			binding.notification.text = getString(
				R.string.server_unsupported_notification,
				server.version,
				ServerRepository.recommendedServerVersion.toString(),
			)
		} else if (!server.setupCompleted) {
			binding.notification.isVisible = true
			binding.notification.text = getString(R.string.server_setup_incomplete)
		} else {
			binding.notification.isGone = true
		}
	}

	private inline fun <reified F : Fragment> navigateFragment(
		args: Bundle = createBundle(),
		keepToolbar: Boolean = false,
		keepHistory: Boolean = true,
	) {
		requireActivity()
			.supportFragmentManager
			.commit {
				if (keepToolbar) {
					replace<StartupToolbarFragment>(R.id.content_view)
					add<F>(R.id.content_view, null, args)
				} else {
					replace<F>(R.id.content_view, null, args)
				}

				if (keepHistory) addToBackStack(null)
			}
	}

	override fun onResume() {
		super.onResume()

		startupViewModel.reloadStoredServers()
		backgroundService.clearBackgrounds()

		val server = serverIdArgument?.let(startupViewModel::getServer)
		if (server != null) startupViewModel.loadUsers(server)
		else navigateFragment<SelectServerFragment>(keepToolbar = true)
	}

	private class UserAdapter(
		private val context: Context,
		private val server: Server,
		private val startupViewModel: StartupViewModel,
		private val authenticationRepository: AuthenticationRepository,
		private val serverUserRepository: ServerUserRepository,
		private val profilePinStore: ProfilePinStore,
		private val requestPin: (ProfilePinRequest) -> Unit,
	) : ListAdapter<User, UserAdapter.ViewHolder>() {
		var onItemPressed: (User) -> Unit = {}

		override fun areItemsTheSame(old: User, new: User): Boolean = old.id == new.id

		override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): ViewHolder {
			val cardView = UserCardView(context)

			return ViewHolder(cardView)
		}

		override fun onBindViewHolder(holder: ViewHolder, user: User) {
			holder.cardView.name = user.name
			holder.cardView.image = startupViewModel.getUserImage(server, user)

			holder.cardView.locked = profilePinStore.hasPin(user.id)

			holder.cardView.setPopupMenu {
				// Everything in this menu needs the current PIN, if there is one
				fun protectedItem(title: Int, onClick: () -> Unit) = item(context.getString(title)) {
					if (profilePinStore.hasPin(user.id)) requestPin(ProfilePinRequest(user, create = false, onSuccess = onClick))
					else onClick()
				}

				// PIN buttons
				val hasPin = profilePinStore.hasPin(user.id)
				protectedItem(if (hasPin) R.string.pin_change else R.string.pin_set) {
					requestPin(ProfilePinRequest(user, create = true) { holder.cardView.locked = true })
				}
				if (hasPin) {
					protectedItem(R.string.pin_remove) {
						profilePinStore.removePin(user.id)
						holder.cardView.locked = false
					}
				}

				// Logout button
				if (user is PrivateUser && user.accessToken != null) {
					protectedItem(R.string.lbl_sign_out) {
						authenticationRepository.logout(user)
					}
				}

				// Remove button
				if (user is PrivateUser) {
					protectedItem(R.string.lbl_remove) {
						serverUserRepository.deleteStoredUser(user)
						startupViewModel.loadUsers(server)
					}
				}
			}

			holder.cardView.setOnClickListener {
				onItemPressed(user)
			}
		}

		private class ViewHolder(
			val cardView: UserCardView,
		) : RecyclerView.ViewHolder(cardView)
	}
}

