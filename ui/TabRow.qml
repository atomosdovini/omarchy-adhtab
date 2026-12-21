import QtQuick
import qs.Commons as Commons
import "../bridge"

Item {
    id: root
    property var row: null
    property real inset: 16
    property var words: []
    property bool selected: false
    property bool waiting: false
    signal hovered(var item, var mouse)
    signal chosen()
    signal closeTab()
    signal toggleMute()

    readonly property var tab: row ? row.tab : null
    readonly property bool canClose: !!row && row.can.indexOf("close") !== -1
    readonly property bool canMute: !!row && row.can.indexOf("mute") !== -1 && !!tab && (tab.audible || tab.muted)
    readonly property var player: Bridge.playerFor(tab)
    readonly property bool hot: hover.hovered
    // Buttons show on the row under the pointer or the selected one.
    readonly property bool acting: (hot || selected) && (canClose || canMute || !!player)
    readonly property real edge: inset - Commons.Style.space(6)

    Accessible.role: Accessible.ListItem
    Accessible.name: tab ? tab.title + ", " + tab.host : ""
    Accessible.selected: selected
    Accessible.onPressAction: chosen()

    Rectangle {
        visible: root.row && !root.row.last && !root.selected
        anchors { left: title.left; right: parent.right; rightMargin: root.inset; bottom: parent.bottom }
        height: 1
        color: Look.hairline
    }
    Rectangle {
        id: fill
        visible: root.selected
        anchors { fill: parent; leftMargin: root.edge; rightMargin: root.edge }
        radius: Look.radius(6)
        color: Look.selected
        Rectangle {
            width: Commons.Style.space(3)
            radius: Look.rounded ? width / 2 : 0
            anchors { left: parent.left; top: parent.top; bottom: parent.bottom; topMargin: Commons.Style.space(4); bottomMargin: Commons.Style.space(4) }
            color: Look.accent
        }
    }

    // The tab on show in its own Chrome window. Not the same as the selection.
    Rectangle {
        visible: root.tab && root.tab.active
        x: root.inset + Commons.Style.space(1)
        anchors.verticalCenter: parent.verticalCenter
        width: Commons.Style.space(4); height: width; radius: width / 2
        color: Look.soft
    }
    Favicon {
        id: icon
        x: root.inset + Commons.Style.space(10)
        anchors.verticalCenter: parent.verticalCenter
        source: root.tab ? root.tab.icon : ""
        tone: root.tab ? root.tab.tone : "color"
    }

    readonly property real titleLeft: icon.x + icon.width + Commons.Style.space(11)
    readonly property real marksWidth: badges.visible ? badges.implicitWidth + Commons.Style.space(8) : 0
    readonly property real room: domain.x - titleLeft - Commons.Style.space(14) - marksWidth

    Matched {
        id: title
        x: root.titleLeft
        anchors.verticalCenter: parent.verticalCenter
        width: Math.max(0, Math.min(naturalWidth, root.room))
        height: parent.height
        text: root.tab ? root.tab.title : ""
        folded: root.tab ? root.tab.foldedTitle : ""
        words: root.words
        opacity: root.waiting ? 0.6 : 1
    }
    Row {
        id: badges
        x: title.x + title.width + Commons.Style.space(8)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Commons.Style.space(5)
        // The sound mark steps aside when the mute button stands in for it.
        readonly property bool sound: !!root.tab && (root.tab.audible || root.tab.muted) && !(root.acting && root.canMute)
        visible: !!root.tab && (root.tab.pinned || sound)
        Label { visible: badges.sound; text: root.tab && root.tab.muted ? Look.glyph.muted : Look.glyph.sound; color: Look.soft; font.pixelSize: Commons.Style.space(14); elide: Text.ElideNone }
        Label { visible: root.tab && root.tab.pinned; text: Look.glyph.pin; color: Look.faint; font.pixelSize: Commons.Style.space(13); elide: Text.ElideNone }
    }
    Matched {
        id: domain
        // Hidden domains still show when they are why a tab matched.
        // Never wider than about two fifths of the row.
        readonly property real most: root.width * 0.38
        visible: Bridge.showDomains || (!!root.tab && words.some(function (w) { return root.tab.foldedHost.indexOf(w) !== -1 }))
        width: visible ? Math.min(naturalWidth, most) : 0
        x: (root.acting ? actions.x : badge.x) - Commons.Style.space(root.acting ? 8 : 13) - width
        height: parent.height
        anchors.verticalCenter: parent.verticalCenter
        text: root.tab ? root.tab.host : ""
        folded: root.tab ? root.tab.foldedHost : ""
        words: root.words
        color: root.selected ? Look.text : Look.soft
        font.pixelSize: Commons.Style.font.bodySmall
    }
    // The Hyprland workspace, when it is certain. The column stays either way,
    // so the domains line up.
    Rectangle {
        id: badge
        readonly property string space: root.tab ? root.tab.ws : ""
        anchors.verticalCenter: parent.verticalCenter
        x: root.width - root.inset - width - Commons.Style.space(1)
        visible: Bridge.showSpaces && !root.acting
        width: Bridge.showSpaces ? Commons.Style.space(22) : 0
        height: Commons.Style.space(17)
        radius: Look.radius(4)
        color: "transparent"
        border.width: space ? 1 : 0
        border.color: root.selected ? Look.soft : Look.outline
        Accessible.name: space ? "Workspace " + space : ""
        Label { anchors.centerIn: parent; text: badge.space; color: root.selected ? Look.text : Look.soft; font.pixelSize: Commons.Style.font.bodySmall; elide: Text.ElideNone }
    }

    HoverHandler { id: hover }
    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onPositionChanged: function (mouse) { root.hovered(root, mouse) }
        onClicked: root.chosen()
    }
    Row {
        id: actions
        z: 2
        visible: root.acting
        x: root.width - root.inset - width + Commons.Style.space(3)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Commons.Style.space(1)
        IconPress {
            visible: !!root.player
            name: root.player && root.player.isPlaying ? "Pause" : "Play"
            glyph: root.player && root.player.isPlaying ? Look.glyph.pause : Look.glyph.play
            implicitWidth: Commons.Style.space(24); implicitHeight: Commons.Style.space(22); glyphSize: Commons.Style.space(15)
            activeFocusOnTab: false
            onPressed: if (root.player) root.player.togglePlaying()
        }
        IconPress {
            visible: root.canMute
            name: root.tab && root.tab.muted ? "Unmute" : "Mute"
            glyph: root.tab && root.tab.muted ? Look.glyph.muted : Look.glyph.sound
            implicitWidth: Commons.Style.space(24); implicitHeight: Commons.Style.space(22); glyphSize: Commons.Style.space(15)
            activeFocusOnTab: false
            onPressed: root.toggleMute()
        }
        IconPress {
            visible: root.canClose
            name: "Close tab"
            glyph: Look.glyph.shut
            implicitWidth: Commons.Style.space(24); implicitHeight: Commons.Style.space(22); glyphSize: Commons.Style.space(15)
            activeFocusOnTab: false
            onPressed: root.closeTab()
        }
    }
}
