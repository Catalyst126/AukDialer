package auk.dialer.vroot.view.screen.settings

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.outlined.ViewAgenda
import androidx.compose.material.icons.outlined.ViewStream
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import auk.dialer.vroot.R
import auk.dialer.vroot.controller.util.PreferenceManager
import auk.dialer.vroot.view.components.AukDivider
import auk.dialer.vroot.view.components.AukExpressiveCard
import auk.dialer.vroot.view.components.AukScaffold
import auk.dialer.vroot.view.components.AukSelectListItem
import auk.dialer.vroot.view.components.AukTopBarTitle
import auk.dialer.vroot.view.theme.aukAccentTopAppBarColors
import auk.dialer.vroot.view.theme.aukExceptBottom
import auk.dialer.vroot.view.theme.aukScrollContentPadding
import com.ramcosta.composedestinations.annotation.Destination
import com.ramcosta.composedestinations.annotation.RootGraph
import com.ramcosta.composedestinations.navigation.DestinationsNavigator
import org.koin.compose.koinInject

@OptIn(ExperimentalMaterial3Api::class)
@Destination<RootGraph>
@Composable
fun NavigationStylesScreen(
    navigator: DestinationsNavigator
) {
    val prefs = koinInject<PreferenceManager>()

    val visibleTabs = remember { prefs.getVisibleBottomNavTabs() }
    val defaultTab = prefs.getInt(PreferenceManager.KEY_DEFAULT_BOTTOM_NAV, PreferenceManager.TAB_RECENTS)
    val sideMenu = prefs.getBoolean(PreferenceManager.KEY_SIDE_MENU, false)
    val iconOnly = prefs.getBoolean(PreferenceManager.KEY_ICON_ONLY_NAV, false)
    var topStyle by remember { mutableIntStateOf(prefs.getTopBarStyle()) }
    var floating by remember { mutableStateOf(prefs.getBoolean(PreferenceManager.KEY_FLOATING_BOTTOM_NAV, false)) }
    val topOptions = listOf(
        stringResource(R.string.settings_bar_style_attached) to PreferenceManager.TOP_BAR_ATTACHED,
        stringResource(R.string.settings_top_bar_style_floating) to PreferenceManager.TOP_BAR_FLOATING,
        stringResource(R.string.settings_top_bar_style_minimal) to PreferenceManager.TOP_BAR_MINIMAL
    )
    val styleOptions = listOf(
        stringResource(R.string.settings_bar_style_attached) to 0,
        stringResource(R.string.settings_bottom_nav_style_floating) to 1
    )

    AukScaffold(
        topBar = {
            TopAppBar(
                colors = aukAccentTopAppBarColors(),
                title = { AukTopBarTitle(stringResource(R.string.settings_navigation_styles)) },
                navigationIcon = {
                    IconButton(onClick = { navigator.navigateUp() }) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = stringResource(R.string.action_back))
                    }
                }
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding.aukExceptBottom()),
            contentPadding = aukScrollContentPadding(16.dp, padding),
            verticalArrangement = Arrangement.spacedBy(20.dp)
        ) {
            item {
                AukExpressiveCard {
                    AukSelectListItem(
                        headline = stringResource(R.string.settings_top_bar_style),
                        supporting = topOptions.first { it.second == topStyle }.first,
                        leadingIcon = Icons.Outlined.ViewAgenda,
                        options = topOptions,
                        selectedValue = topStyle,
                        onValueChange = {
                            topStyle = it
                            prefs.setInt(PreferenceManager.KEY_TOP_BAR_STYLE, it)
                        },
                        preview = { HeaderStylePreview(it) }
                    )
                    AukDivider(Modifier.padding(horizontal = 16.dp))
                    AukSelectListItem(
                        headline = stringResource(R.string.settings_bottom_nav_style),
                        supporting = if (sideMenu) {
                            stringResource(R.string.settings_bottom_nav_style_side_menu)
                        } else {
                            styleOptions[if (floating) 1 else 0].first
                        },
                        leadingIcon = Icons.Outlined.ViewStream,
                        options = styleOptions,
                        selectedValue = if (floating) 1 else 0,
                        enabled = !sideMenu,
                        onValueChange = {
                            floating = it == 1
                            prefs.setBoolean(PreferenceManager.KEY_FLOATING_BOTTOM_NAV, floating)
                        }
                    )
                }
            }
            if (!sideMenu) {
                item {
                    BottomNavigationPreview(visibleTabs, iconOnly, floating, defaultTab)
                }
            }
        }
    }
}
