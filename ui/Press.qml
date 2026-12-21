import QtQuick

// Anything that can be pressed: mouse, Tab focus, Enter or Space, one ring.
Rectangle {
    id: root
    property string name: ""
    property bool enabledPress: true
    readonly property bool hot: mouse.containsMouse && enabledPress
    signal pressed()

    color: hot ? Look.hover : "transparent"
    radius: Look.radius(7)
    border.width: activeFocus ? 2 : 0
    border.color: Look.accent
    activeFocusOnTab: enabledPress && visible

    Accessible.role: Accessible.Button
    Accessible.name: name
    Accessible.onPressAction: if (enabledPress) pressed()
    Keys.onPressed: function (event) {
        if (event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter && event.key !== Qt.Key_Space) return
        event.accepted = true
        if (enabledPress && !event.isAutoRepeat) pressed()
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        enabled: root.enabledPress
        cursorShape: Qt.PointingHandCursor
        onClicked: root.pressed()
    }
}
