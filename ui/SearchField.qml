import QtQuick
import qs.Commons as Commons

Rectangle {
    id: root
    property alias text: field.text
    property alias input: field
    signal edited()
    signal key(var event)
    function clear() { field.clear() }
    function focusInput() { field.forceActiveFocus() }

    implicitHeight: Commons.Style.space(38)
    radius: Look.radius(9)
    color: Look.control
    border.width: field.activeFocus && field.text.length > 0 ? 2 : 1
    border.color: field.activeFocus ? (field.text.length > 0 ? Look.accent : Commons.Util.mix(Look.outline, Look.accent, 0.55)) : Look.outline
    Behavior on border.color { ColorAnimation { duration: Commons.Style.duration(100) } }

    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: root.focusInput() }
    Label {
        id: icon
        anchors { left: parent.left; leftMargin: Commons.Style.space(13); verticalCenter: parent.verticalCenter }
        text: Look.glyph.search
        font.pixelSize: Commons.Style.space(17)
        color: Look.soft
        elide: Text.ElideNone
    }
    TextInput {
        id: field
        anchors { left: icon.right; leftMargin: Commons.Style.space(11); right: end.left; rightMargin: Commons.Style.space(6); verticalCenter: parent.verticalCenter }
        focus: true
        activeFocusOnTab: true
        clip: true
        maximumLength: 200
        color: Look.text
        selectionColor: Look.match
        selectedTextColor: Look.text
        font.family: Look.font
        font.pixelSize: Commons.Style.font.title
        Accessible.role: Accessible.EditableText
        Accessible.name: "Search tabs, websites or profiles"
        onTextChanged: root.edited()
        Keys.priority: Keys.BeforeItem
        Keys.onPressed: function (event) { root.key(event) }
    }
    Label {
        anchors { fill: field }
        visible: field.text.length === 0 && field.preeditText.length === 0
        text: "Search tabs, websites or profiles…"
        color: Look.faint
        font.pixelSize: field.font.pixelSize
    }
    Item {
        id: end
        anchors { right: parent.right; rightMargin: Commons.Style.space(8); verticalCenter: parent.verticalCenter }
        width: Commons.Style.space(26); height: width
        KeyCap { anchors.centerIn: parent; visible: field.text.length === 0; text: "/"; implicitHeight: Commons.Style.space(22) }
        IconPress {
            anchors.fill: parent
            visible: field.text.length > 0
            glyph: Look.glyph.close
            name: "Clear search"
            onPressed: { root.clear(); root.focusInput() }
        }
    }
}
