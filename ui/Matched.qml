import QtQuick
import qs.Commons as Commons
import "../bridge/Rows.js" as Rows

// One line of plain text with the matching parts marked. The marks are
// rectangles behind the text, so page titles are never parsed as markup.
Item {
    id: root
    property string text: ""
    property string folded: ""
    property var words: []
    property alias color: label.color
    property alias font: label.font
    property alias horizontalAlignment: label.horizontalAlignment
    readonly property real naturalWidth: Math.ceil(metrics.advanceWidth(text)) + 1
    readonly property var marks: words.length > 0 ? Rows.spans(folded, words) : []
    readonly property real start: horizontalAlignment === Text.AlignRight ? Math.max(0, width - naturalWidth) : 0

    implicitWidth: naturalWidth
    implicitHeight: label.implicitHeight
    clip: marks.length > 0

    FontMetrics { id: metrics; font: label.font }
    Repeater {
        model: root.marks
        Rectangle {
            required property var modelData
            readonly property real from: metrics.advanceWidth(root.text.substring(0, modelData[0]))
            x: root.start + from - 2
            width: metrics.advanceWidth(root.text.substring(0, modelData[1])) - from + 4
            anchors.verticalCenter: label.verticalCenter
            height: Math.min(root.height, metrics.height + 2)
            radius: Look.radius(3)
            color: Look.match
        }
    }
    Label { id: label; anchors.fill: parent; text: root.text }
}
