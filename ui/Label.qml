import QtQuick
import qs.Commons as Commons

// Text that never interprets markup. Titles come from web pages.
Text {
    textFormat: Text.PlainText
    color: Look.text
    font.family: Look.font
    font.pixelSize: Commons.Style.font.body
    elide: Text.ElideRight
    verticalAlignment: Text.AlignVCenter
}
