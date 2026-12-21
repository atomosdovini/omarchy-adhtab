import QtQuick
import qs.Commons as Commons

// A labelled button: outlined, or filled with the accent when `strong`.
Press {
    id: root
    property string text: ""
    property bool strong: false
    name: text
    implicitWidth: label.implicitWidth + Commons.Style.space(24)
    implicitHeight: Commons.Style.space(28)
    color: strong ? (hot ? Qt.lighter(Look.accent, 1.08) : Look.accent) : hot ? Look.hover : Look.control
    border.width: activeFocus ? 2 : strong ? 0 : 1
    border.color: activeFocus ? (strong ? Look.text : Look.accent) : Look.outline
    Label {
        id: label
        anchors.centerIn: parent
        text: root.text
        color: root.strong ? Look.ink : Look.text
        font.weight: root.strong ? Font.DemiBold : Font.Normal
        elide: Text.ElideNone
    }
}
