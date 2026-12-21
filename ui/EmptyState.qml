import QtQuick
import qs.Commons as Commons
import "../bridge"

Item {
    id: root
    property string view: ""
    property string query: ""
    property bool filtered: false
    property real inset: 16
    signal act()

    readonly property var copy: ({
        waiting: { icon: Look.glyph.link, title: Bridge.phase === "lost" ? "Reconnecting…" : "Starting…", body: "Your tabs will be back in a moment.", action: "" },
        none: { icon: "", title: "Connect Chrome", body: "Add the ADHTab extension to each Chrome profile you use. It takes about a minute.", action: "Show me how" },
        empty: { icon: Look.glyph.web, title: "No open tabs", body: "Your profiles are connected. Open a page in Chrome and it shows up here.", action: "" },
        nomatch: { icon: Look.glyph.search, title: "Nothing matches “" + query + "”", body: filtered ? "Only one profile is being searched." : "Try part of a title, a website or a profile name.", action: "Clear search" }
    })[view] || ({ icon: "", title: "", body: "", action: "" })

    Column {
        anchors.centerIn: parent
        width: parent.width - root.inset * 4
        spacing: Commons.Style.space(7)
        Mark { visible: root.view === "none"; anchors.horizontalCenter: parent.horizontalCenter; size: Commons.Style.space(40) }
        Label { visible: root.copy.icon !== ""; anchors.horizontalCenter: parent.horizontalCenter; text: root.copy.icon; color: Look.faint; font.pixelSize: Commons.Style.space(28); elide: Text.ElideNone }
        Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: root.copy.title; font.pixelSize: Commons.Style.font.title; font.bold: true }
        Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: root.copy.body; color: Look.soft; wrapMode: Text.WordWrap; lineHeight: 1.2 }
        Item { width: 1; height: Commons.Style.space(3); visible: button.visible }
        TextPress { id: button; visible: root.copy.action !== ""; anchors.horizontalCenter: parent.horizontalCenter; text: root.copy.action; strong: true; onPressed: root.act() }
    }
}
