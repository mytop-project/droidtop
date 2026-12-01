package dev.droidtop.shell.desktop

import androidx.compose.runtime.Composable
import dev.droidtop.library.LibraryEntry
import dev.droidtop.library.settings.CatalogScreen
import dev.droidtop.shell.gamepad.query.LauncherSearchApp

typealias DesktopSearchContent = @Composable (
    initialText: String,
    games: List<LibraryEntry>?,
    findApps: suspend (String) -> List<LauncherSearchApp>,
    onOpen: (LibraryEntry) -> Unit,
    settingsRoot: CatalogScreen?,
    onDismiss: () -> Unit,
) -> Unit
