package org.jellyfin.androidtv.ui.home

import androidx.leanback.widget.Row
import org.jellyfin.androidtv.ui.presentation.MutableObjectAdapter
import org.jellyfin.sdk.model.api.BaseItemDto

/**
 * The large featured item shown above all other rows in the home screen.
 */
class HeroRow(val item: BaseItemDto) : Row()

/**
 * Add a row above all other rows, but always below the [HeroRow] when there is one.
 */
fun MutableObjectAdapter<Row>.addFirst(row: Row) {
	val index = if (size() > 0 && get(0) is HeroRow) 1 else 0
	add(index, row)
}
