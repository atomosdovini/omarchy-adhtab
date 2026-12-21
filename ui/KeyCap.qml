import QtQuick
import qs.Commons as Commons

Rectangle {
    id: root
    property string text: ""
    property bool glyph: false
    implicitHeight: Commons.Style.space(20)
    implicitWidth: Math.max(implicitHeight + Commons.Style.space(3), label.implicitWidth + Commons.Style.space(12))
    radius: Look.radius(4)
    color: "transparent"
    border.width: 1
    border.color: Look.outline
    Label {
        id: label
        anchors.centerIn: parent
        text: root.text
        color: Look.soft
        font.pixelSize: root.glyph ? Commons.Style.space(13) : Commons.Style.font.bodySmall
        elide: Text.ElideNone
    }
}
