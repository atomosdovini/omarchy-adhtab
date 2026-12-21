import QtQuick
import qs.Commons as Commons

Press {
    id: root
    property string glyph: ""
    property color tint: hot || activeFocus ? Look.text : Look.soft
    property real glyphSize: Commons.Style.space(17)
    implicitWidth: Commons.Style.space(28)
    implicitHeight: Commons.Style.space(28)
    Label { anchors.centerIn: parent; text: root.glyph; color: root.tint; font.pixelSize: root.glyphSize; elide: Text.ElideNone }
}
