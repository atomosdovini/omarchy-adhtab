import QtQuick
import Quickshell
import qs.Ui as Ui
import qs.Commons as Commons
import "bridge"
import "ui"

// The bar entry: up to three profile initials and the number of open tabs.
// The panel is only built the first time it opens.
Ui.BarWidget {
    id: root
    moduleName: "io.github.atomosdovini.adhtab"

    property bool opened: false
    property bool popoutSwitchClosing: false
    readonly property var profiles: Bridge.sessions.slice(0, 3)
    readonly property bool connected: profiles.length > 0

    function open() { panel.active = true; opened = true }
    function close() { opened = false }
    function toggle() { opened ? close() : open() }
    function closeForPopoutSwitch() {
        popoutSwitchClosing = true
        close()
        Qt.callLater(function () { root.popoutSwitchClosing = false })
    }

    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight

    Ui.WidgetButton {
        id: button
        anchors.fill: parent
        bar: root.bar
        text: " "
        labelVisible: false
        fixedWidth: root.vertical ? -1 : pill.width + Commons.Style.space(8)
        fixedHeight: root.vertical ? pill.height + Commons.Style.space(8) : -1
        tooltipText: root.opened ? "" : root.connected
            ? Bridge.tabCount + (Bridge.tabCount === 1 ? " tab in " : " tabs in ") + Bridge.sessions.length + (Bridge.sessions.length === 1 ? " profile" : " profiles")
            : "ADHTab: no Chrome profile connected"
        onPressed: function (b) { if (b === Qt.LeftButton) root.toggle() }

        Rectangle {
            id: pill
            readonly property real avatar: Math.round(Math.min(Commons.Style.space(15), root.barSize - 10))
            readonly property real pad: Commons.Style.space(root.connected ? 4 : 5)
            anchors.centerIn: parent
            scale: button.pressScale
            width: root.vertical ? Math.min(root.barSize - 4, content.implicitWidth + pad * 2) : content.implicitWidth + pad * 2
            height: root.vertical ? content.implicitHeight + pad * 2 : Math.min(root.barSize - 4, avatar + Commons.Style.space(6))
            radius: Look.rounded ? Math.min(width, height) / 2 : 0
            color: root.opened ? Commons.Util.alpha(Look.accent, 0.16) : "transparent"
            border.width: root.connected || root.opened ? 1 : 0
            border.color: root.opened ? Look.accent : Commons.Util.alpha(button.foreground, 0.24)
            Behavior on border.color { ColorAnimation { duration: Commons.Style.duration(120) } }

            Grid {
                id: content
                anchors.centerIn: parent
                rows: root.vertical ? -1 : 1
                columns: root.vertical ? 1 : -1
                spacing: Commons.Style.space(5)
                horizontalItemAlignment: Grid.AlignHCenter
                verticalItemAlignment: Grid.AlignVCenter

                Mark {
                    visible: !root.connected
                    size: Commons.Style.bar.iconSize + 4
                    stroke: 3
                    back: button.foreground
                    front: button.foreground
                    opacity: 0.6
                }
                Grid {
                    visible: root.connected
                    rows: root.vertical ? -1 : 1
                    columns: root.vertical ? 1 : -1
                    spacing: -Commons.Style.space(4)
                    Repeater {
                        model: root.profiles
                        Avatar {
                            required property var modelData
                            profile: modelData.profile
                            size: pill.avatar
                            ring: 1
                            ringColor: root.bar && !root.bar.transparent ? root.bar.background : Look.surface
                        }
                    }
                }
                Text {
                    visible: root.connected && Bridge.showCount
                    text: Bridge.tabCount
                    textFormat: Text.PlainText
                    color: button.foreground
                    font.family: button.fontFamily
                    font.pixelSize: button.fontSize
                    renderType: Text.NativeRendering
                    rightPadding: root.vertical ? 0 : Commons.Style.space(3)
                }
            }
        }
    }

    Loader {
        id: panel
        active: false
        sourceComponent: Component { Panel { bar: root.bar; owner: root; anchorItem: button } }
    }
}
