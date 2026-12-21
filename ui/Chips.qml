import QtQuick
import qs.Commons as Commons
import "../bridge"

// "All tabs" and one chip per profile. Scrolls sideways when they do not fit.
ListView {
    id: root
    property string current: ""
    signal picked(string key)

    readonly property var entries: [{ key: "", name: "All tabs", color: "" }].concat(Bridge.sessions.map(function (s) {
        return { key: s.key, name: s.profile.name, color: s.profile.color }
    }))
    implicitHeight: Commons.Style.space(27)
    orientation: ListView.Horizontal
    spacing: Commons.Style.space(8)
    boundsBehavior: Flickable.StopAtBounds
    clip: contentWidth > width
    model: entries
    WheelHandler {
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        enabled: root.contentWidth > root.width
        onWheel: function (event) {
            var by = event.angleDelta.x || event.angleDelta.y
            root.contentX = Math.max(root.originX, Math.min(root.originX + root.contentWidth - root.width, root.contentX - by))
        }
    }
    delegate: Press {
        id: chip
        required property var modelData
        required property int index
        readonly property bool on: root.current === modelData.key
        name: (modelData.key ? "Only " : "") + modelData.name
        height: root.height
        width: line.implicitWidth + Commons.Style.space(24)
        radius: Look.radius(8)
        color: on ? Look.accent : hot ? Look.hover : Look.control
        border.width: activeFocus ? 2 : on ? 0 : 1
        border.color: activeFocus ? (on ? Look.text : Look.accent) : Look.outline
        onActiveFocusChanged: if (activeFocus) root.positionViewAtIndex(index, ListView.Contain)
        onPressed: root.picked(on ? "" : modelData.key)
        Row {
            id: line
            anchors.centerIn: parent
            spacing: Commons.Style.space(7)
            Rectangle {
                visible: chip.modelData.key !== ""
                anchors.verticalCenter: parent.verticalCenter
                width: Commons.Style.space(9); height: width; radius: width / 2
                color: Look.profile(chip.modelData.color)
                border.width: chip.on ? 1 : 0
                border.color: Look.ink
            }
            Label {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(implicitWidth, Commons.Style.space(150))
                text: chip.modelData.name
                color: chip.on ? Look.ink : Look.text
                font.weight: chip.on ? Font.DemiBold : Font.Normal
            }
        }
    }
}
