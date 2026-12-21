import QtQuick
import qs.Ui as Ui
import qs.Commons as Commons

// The popover: Omarchy's KeyboardPanel around ADHTab's content.
Ui.KeyboardPanel {
    id: panel
    // True from Enter until the broker has confirmed the switch. The panel
    // gives up the keyboard meanwhile, so it cannot take focus back.
    readonly property bool switching: loadedContent ? loadedContent.switching : false
    readonly property real tallest: Math.round((screenH || 900) * 0.8)

    open: owner ? owner.opened : false
    yielding: switching
    focusTarget: loadedContent ? loadedContent.searchField : null
    padding: 0
    borderSpec: Commons.Border.flat(Look.edge, 1)
    contentWidth: fittedContentWidth(Commons.Style.space(504))
    contentHeight: fittedContentHeight(loadedContentHeight, tallest)

    content: Component {
        Content {
            limit: panel.tallest - panel.verticalContentInset
            // Only a top bar lets the panel shrink without moving the search
            // field, so elsewhere it keeps its height while you type.
            steady: panel.barPos !== "top"
            active: panel.open
            onDismiss: panel.close()
        }
    }
}
