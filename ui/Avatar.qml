import QtQuick

// A profile's coloured initial.
Rectangle {
    id: root
    property var profile: null
    property real size: 24
    property real ring: 0
    property color ringColor: "transparent"
    implicitWidth: size + ring * 2
    implicitHeight: size + ring * 2
    radius: height / 2
    color: ringColor
    Rectangle {
        anchors.centerIn: parent
        width: root.size; height: root.size; radius: height / 2
        color: Look.profile(root.profile ? root.profile.color : "")
        Label {
            anchors.centerIn: parent
            text: root.profile ? root.profile.initial : ""
            color: "#0b1020"
            font.pixelSize: Math.round(root.size * 0.52)
            font.bold: true
            elide: Text.ElideNone
        }
    }
}
