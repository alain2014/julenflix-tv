package org.jellyfin.androidtv.ui.home

import org.jellyfin.androidtv.data.repository.ItemRepository
import org.jellyfin.sdk.api.client.ApiClient
import org.jellyfin.sdk.api.client.extensions.itemsApi
import org.jellyfin.sdk.api.client.extensions.tvShowsApi
import org.jellyfin.sdk.model.api.BaseItemDto
import org.jellyfin.sdk.model.api.BaseItemKind
import org.jellyfin.sdk.model.api.ImageType
import org.jellyfin.sdk.model.api.ItemSortBy
import org.jellyfin.sdk.model.api.SortOrder
import java.time.Instant
import java.util.UUID
import kotlin.time.Duration.Companion.hours

class HeroRepository(
	private val api: ApiClient,
) {
	/**
	 * Get the item to feature in the home screen: one of the latest unwatched movies or series the current user has access to. If
	 * everything is watched already any of the latest items is used. A different item is returned every hour, so the featured item stays
	 * the same when returning to the home screen from another screen.
	 */
	suspend fun getFeaturedItem(): BaseItemDto? {
		val items = getLatestItems(unwatchedOnly = true).ifEmpty { getLatestItems(unwatchedOnly = false) }
		if (items.isEmpty()) return null

		val hour = Instant.now().toEpochMilli() / 1.hours.inWholeMilliseconds
		return items[(hour % items.size).toInt()]
	}

	private suspend fun getLatestItems(unwatchedOnly: Boolean): List<BaseItemDto> = api.itemsApi.getItems(
		recursive = true,
		includeItemTypes = setOf(BaseItemKind.MOVIE, BaseItemKind.SERIES),
		imageTypes = setOf(ImageType.BACKDROP),
		isPlayed = if (unwatchedOnly) false else null,
		sortBy = setOf(ItemSortBy.DATE_CREATED),
		sortOrder = setOf(SortOrder.DESCENDING),
		fields = ItemRepository.browseFields,
		enableTotalRecordCount = false,
		limit = ITEM_LIMIT,
	).content.items.filter { item -> !item.overview.isNullOrBlank() }

	/**
	 * Get the id of the item to start when playing the featured [item]. For series this is the episode the user should watch next.
	 */
	suspend fun getPlayableItemId(item: BaseItemDto): UUID {
		if (item.type != BaseItemKind.SERIES) return item.id

		val nextUp = api.tvShowsApi.getNextUp(
			seriesId = item.id,
			enableResumable = true,
			limit = 1,
		).content.items.firstOrNull()

		return nextUp?.id ?: item.id
	}

	companion object {
		private const val ITEM_LIMIT = 20
	}
}
