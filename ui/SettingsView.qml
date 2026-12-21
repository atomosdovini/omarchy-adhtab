import QtQuick
import Quickshell
import qs.Ui as Ui
import qs.Commons as Commons
import "../bridge"

// The panel's options and the state of the Chrome connection.
Flickable {
    id: root
    property real inset: 16
    implicitHeight: column.implicitHeight
    contentHeight: column.implicitHeight
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    Ui.WheelScroll { flickable: root }

    readonly property bool linked: !!Bridge.link && Bridge.link.registered === true
    property bool copied: false
    Timer { id: copiedTimer; interval: 1800; onTriggered: root.copied = false }

    component Option: Press {
        id: option
        property string title: ""
        property string note: ""
        property bool on: false
        name: title + (on ? ", on" : ", off")
        width: parent.width
        implicitHeight: Commons.Style.space(42)
        Accessible.role: Accessible.CheckBox
        Accessible.checked: on
        Column {
            anchors { left: parent.left; leftMargin: Commons.Style.space(6); right: toggle.left; rightMargin: Commons.Style.space(10); verticalCenter: parent.verticalCenter }
            Label { width: parent.width; text: option.title }
            Label { width: parent.width; text: option.note; color: Look.faint; font.pixelSize: Commons.Style.font.bodySmall }
        }
        Ui.ToggleSwitch { id: toggle; anchors { right: parent.right; rightMargin: Commons.Style.space(6); verticalCenter: parent.verticalCenter } interactive: false; checked: option.on; foreground: Look.text; accent: Look.accent }
    }
    component Heading: Label {
        topPadding: Commons.Style.space(12)
        bottomPadding: Commons.Style.space(5)
        leftPadding: Commons.Style.space(6)
        color: Look.soft
        font.bold: true
        font.pixelSize: Commons.Style.font.bodySmall
    }
    component Step: Item {
        id: step
        property string mark: ""
        property bool done: false
        property string text: ""
        property string action: ""
        signal act()
        width: parent.width
        implicitHeight: Math.max(Commons.Style.space(36), words.implicitHeight + Commons.Style.space(12))
        Rectangle {
            id: dot
            x: Commons.Style.space(6)
            anchors.verticalCenter: parent.verticalCenter
            width: Commons.Style.space(20); height: width; radius: Look.rounded ? width / 2 : 0
            color: step.done ? Look.selected : "transparent"
            border.width: step.done ? 0 : 1
            border.color: Look.outline
            Label { anchors.centerIn: parent; text: step.done ? Look.glyph.check : step.mark; font.pixelSize: Commons.Style.font.bodySmall; color: step.done ? Look.text : Look.soft; elide: Text.ElideNone }
        }
        Label {
            id: words
            anchors { left: dot.right; leftMargin: Commons.Style.space(10); right: go.visible ? go.left : parent.right; rightMargin: Commons.Style.space(8); verticalCenter: parent.verticalCenter }
            text: step.text
            wrapMode: Text.WordWrap
            lineHeight: 1.15
        }
        TextPress { id: go; visible: step.action !== ""; anchors { right: parent.right; rightMargin: Commons.Style.space(6); verticalCenter: parent.verticalCenter } implicitHeight: Commons.Style.space(26); text: step.action; onPressed: step.act() }
    }

    Column {
        id: column
        x: root.inset - Commons.Style.space(6)
        width: root.width - x * 2
        bottomPadding: Commons.Style.space(10)

        Heading { text: "Panel" }
        Option { title: "Show domains"; note: "The website, next to each title"; on: Bridge.showDomains; onPressed: Bridge.remember("showDomains", !on) }
        Option { title: "Show count in the bar"; note: "How many tabs are open"; on: Bridge.showCount; onPressed: Bridge.remember("showCount", !on) }
        Option { title: "Show workspaces"; note: "The Hyprland workspace of each tab"; on: Bridge.showSpaces; onPressed: Bridge.remember("showSpaces", !on) }
        Option { title: "Compact rows"; note: "Fit more tabs on screen"; on: Bridge.compact; onPressed: Bridge.remember("compact", !on) }

        Heading { text: Bridge.sessions.length ? "Connected profiles" : "Connect Chrome" }
        Repeater {
            model: Bridge.sessions
            Item {
                id: person
                required property var modelData
                width: column.width
                height: Commons.Style.space(36)
                Avatar { id: face; x: Commons.Style.space(6); anchors.verticalCenter: parent.verticalCenter; size: Commons.Style.space(20); profile: person.modelData.profile }
                Label {
                    anchors { left: face.right; leftMargin: Commons.Style.space(10); right: edit.left; rightMargin: Commons.Style.space(8); verticalCenter: parent.verticalCenter }
                    text: person.modelData.profile.name
                }
                TextPress {
                    id: edit
                    anchors { right: parent.right; rightMargin: Commons.Style.space(6); verticalCenter: parent.verticalCenter }
                    implicitHeight: Commons.Style.space(26)
                    text: person.modelData.profile.named ? "Edit" : "Name it"
                    onPressed: Bridge.openProfileOptions(person.modelData.id)
                }
            }
        }
        Heading { visible: Bridge.sessions.length > 0; text: "Add another profile" }
        Step {
            mark: "1"
            done: root.linked
            text: Bridge.linkError || (root.linked ? "Chrome can reach ADHTab." : "Let Chrome reach ADHTab. This writes one small file in Chrome's folder.")
            action: root.linked ? "" : "Connect Chrome"
            onAct: Bridge.connectChrome()
        }
        Step { mark: "2"; text: "In that Chrome profile, open chrome://extensions and turn on Developer mode." }
        Step {
            mark: "3"
            text: "Choose Load unpacked, press Ctrl+L and paste this folder."
            action: root.copied ? "Copied" : "Copy folder"
            onAct: { Quickshell.clipboardText = Bridge.extensionDir; root.copied = true; copiedTimer.restart() }
        }
    }
}
