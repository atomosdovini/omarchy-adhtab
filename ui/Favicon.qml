import QtQuick
import QtQuick.Effects
import qs.Commons as Commons

// Chrome's cached icon for the page, from the broker's private folder. A flat
// icon that would vanish on this theme (GitHub's on a dark one) takes the text
// colour. No icon, or a broken one, becomes a globe.
Item {
    id: root
    property string source: ""
    property string tone: "color"
    property real size: Commons.Style.space(17)
    readonly property bool retint: (tone === "dark" && Look.dark) || (tone === "light" && !Look.dark)
    implicitWidth: size
    implicitHeight: size

    Image {
        id: image
        anchors.fill: parent
        source: root.source ? "file://" + root.source : ""
        asynchronous: true
        smooth: true
        mipmap: true
        fillMode: Image.PreserveAspectFit
        visible: status === Image.Ready && !root.retint
    }
    MultiEffect {
        anchors.fill: parent
        visible: image.status === Image.Ready && root.retint
        source: image
        brightness: 1
        colorization: 1
        colorizationColor: Look.text
    }
    Label {
        anchors.centerIn: parent
        visible: image.status !== Image.Ready
        text: Look.glyph.web
        color: Look.faint
        font.pixelSize: root.size
        elide: Text.ElideNone
    }
}
