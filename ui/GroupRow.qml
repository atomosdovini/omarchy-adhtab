import QtQuick
import qs.Commons as Commons

Press {
    id: root
    property var row: null
    property real inset: 16
    property bool single: false
    signal toggled()

    name: row ? (row.closed ? "Expand " : "Collapse ") + row.profile.name : ""
    color: "transparent"
    radius: 0
    border.width: 0
    onPressed: toggled()

    Rectangle {
        visible: root.row && !root.row.first
        x: root.inset; width: parent.width - root.inset * 2; height: 1
        color: Look.line
    }
    Rectangle {
        anchors { fill: parent; margins: Commons.Style.space(3); leftMargin: root.inset - Commons.Style.space(6); rightMargin: root.inset - Commons.Style.space(6) }
        radius: Look.radius(7)
        color: root.hot ? Look.control : "transparent"
        border.width: root.activeFocus ? 2 : 0
        border.color: Look.accent
    }
    Avatar {
        id: avatar
        x: root.inset
        anchors.verticalCenter: parent.verticalCenter
        size: Math.min(Commons.Style.space(25), root.height - Commons.Style.space(10))
        profile: root.row ? root.row.profile : null
    }
    Label {
        anchors { left: avatar.right; leftMargin: Commons.Style.space(10); right: count.left; rightMargin: Commons.Style.space(10); verticalCenter: parent.verticalCenter }
        text: root.row ? root.row.profile.name : ""
        font.pixelSize: Commons.Style.space(15)
        font.bold: true
    }
    Label {
        id: count
        anchors { right: chevron.left; rightMargin: Commons.Style.space(6); verticalCenter: parent.verticalCenter }
        text: root.row ? root.row.count + (root.row.truncated ? "+" : "") : ""
        color: Look.soft
        elide: Text.ElideNone
    }
    Label {
        id: chevron
        anchors { right: parent.right; rightMargin: root.inset + Commons.Style.space(1); verticalCenter: parent.verticalCenter }
        width: Commons.Style.space(22)
        horizontalAlignment: Text.AlignHCenter
        text: root.row && root.row.closed ? Look.glyph.right : Look.glyph.down
        color: Look.soft
        font.pixelSize: Commons.Style.space(19)
        elide: Text.ElideNone
    }
}
