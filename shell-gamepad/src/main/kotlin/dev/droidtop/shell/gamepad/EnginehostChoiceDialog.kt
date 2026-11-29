package dev.droidtop.shell.gamepad

import androidx.compose.foundation.layout.width
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import dev.droidtop.library.EnginehostRunOption
import dev.droidtop.shell.gamepad.input.GamepadAction
import dev.droidtop.shell.gamepad.input.GatePadInThisDialog

internal class EnginehostChoiceRequest(
    val game: String,
    val options: List<EnginehostRunOption>,
    val onChosen: (EnginehostRunOption) -> Unit,
)

@Composable
internal fun EnginehostChoiceDialog(
    request: EnginehostChoiceRequest,
    onPick: (EnginehostRunOption) -> Unit,
    onCancel: () -> Unit,
) {
    var selected by remember { mutableIntStateOf(0) }
    val groups = listOf(request.options.map { DialogChoice(it.label) }, listOf(DialogChoice("Cancel")))
    fun choose(index: Int) {
        val option = request.options.getOrNull(index)
        if (option == null) onCancel() else onPick(option)
    }

    val window = LocalShellWindow.current
    ShellDialog(onDismissRequest = onCancel) {
        GatePadInThisDialog()
        MenuPanel(
            modifier = Modifier.width(window.panelWidth(440.dp)),
            title = "Choose an Enginehost runtime",
            focusLabel = "Enginehost runtime chooser",
            onPad = { press ->
                when (press.action) {
                    GamepadAction.UP, GamepadAction.DOWN -> selected = menuMove(selected, request.options.size + 1, press)
                    GamepadAction.A -> choose(selected)
                    GamepadAction.B -> onCancel()
                    else -> Unit
                }
                true
            },
        ) {
            Text(request.game, color = MenuTokens.OnSurfaceMuted, style = TypeRole.supporting)
            DialogChoices(groups, selected) { choose(it) }
        }
    }
}
