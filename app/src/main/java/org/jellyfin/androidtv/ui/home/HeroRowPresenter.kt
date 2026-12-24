package org.jellyfin.androidtv.ui.home

import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.core.view.isVisible
import androidx.leanback.widget.RowPresenter
import org.jellyfin.androidtv.R
import org.jellyfin.androidtv.databinding.RowHeroBinding
import org.jellyfin.androidtv.util.apiclient.getUrl
import org.jellyfin.androidtv.util.apiclient.itemImages
import org.jellyfin.sdk.api.client.ApiClient
import org.jellyfin.sdk.model.api.BaseItemDto
import org.jellyfin.sdk.model.api.ImageType

class HeroRowPresenter(
	private val api: ApiClient,
	private val onPlay: (item: BaseItemDto) -> Unit,
	private val onShowDetails: (item: BaseItemDto) -> Unit,
) : RowPresenter() {
	class ViewHolder(val binding: RowHeroBinding) : RowPresenter.ViewHolder(binding.root)

	init {
		headerPresenter = null
		selectEffectEnabled = false
	}

	override fun isUsingDefaultSelectEffect() = false

	override fun createRowViewHolder(parent: ViewGroup): RowPresenter.ViewHolder =
		ViewHolder(RowHeroBinding.inflate(LayoutInflater.from(parent.context), parent, false))

	override fun onBindRowViewHolder(holder: RowPresenter.ViewHolder, item: Any) {
		super.onBindRowViewHolder(holder, item)

		if (holder !is ViewHolder || item !is HeroRow) return
		val baseItem = item.item

		with(holder.binding) {
			// Prefer the logo of the item, fall back to a plain text title
			val logo = baseItem.itemImages[ImageType.LOGO]
			title.text = baseItem.name
			title.isVisible = logo == null
			this.logo.contentDescription = baseItem.name
			this.logo.isVisible = logo != null
			if (logo != null) this.logo.load(url = logo.getUrl(api, maxHeight = LOGO_MAX_HEIGHT))

			infoRow.item = baseItem
			infoRow.includeRuntime = true

			overview.text = baseItem.overview?.replace(WHITESPACE, " ")

			val canResume = (baseItem.userData?.playbackPositionTicks ?: 0L) > 0L
			play.setText(if (canResume) R.string.hero_resume else R.string.lbl_play)
			play.setOnClickListener { onPlay(baseItem) }
			details.setOnClickListener { onShowDetails(baseItem) }
		}
	}

	override fun onUnbindRowViewHolder(holder: RowPresenter.ViewHolder) {
		if (holder is ViewHolder) with(holder.binding) {
			play.setOnClickListener(null)
			details.setOnClickListener(null)
		}

		super.onUnbindRowViewHolder(holder)
	}

	companion object {
		private const val LOGO_MAX_HEIGHT = 240
		private val WHITESPACE = Regex("\\s+")
	}
}
