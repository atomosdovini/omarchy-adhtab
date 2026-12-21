import QtQuick
import Quickshell
import qs.Ui as Ui
import qs.Commons as Commons
import "../bridge"
import "../bridge/Rows.js" as Rows

FocusScope {
    id: root

    property bool active: false
    property real limit: 600
    property bool steady: false
    property alias searchField: search.input
    signal dismiss()

    // --- state ----------------------------------------------------------------

    property bool settings: false
    property string filter: ""
    property var searchFolds: ({})   // groups folded while narrowed only
    property string selected: ""     // row key; "" when nothing is selected
    property int lastIndex: 0
    property bool untouched: true    // no tab was selected since opening
    property int pending: 0          // request number of the switch under way
    property var target: null        // what `pending` or a failure is about
    property string trouble: ""
    readonly property bool switching: pending !== 0
    readonly property bool searching: search.text.trim().length > 0
    readonly property bool narrowed: searching || filter !== ""  // groups open for now

    readonly property var built: Rows.build(Bridge.sessions, search.text, filter, Bridge.collapsed, searchFolds)
    readonly property var rows: built.rows
    readonly property var words: built.words
    readonly property var rowOf: {
        var map = ({})
        for (let i = 0; i < rows.length; i++) map[rows[i].key] = rows[i]
        return map
    }
    readonly property bool allFolded: Bridge.sessions.length > 0
        && Bridge.sessions.every(function (s) { return !!Bridge.collapsed[s.key] })
    readonly property string view: settings ? "settings"
        : Bridge.phase !== "ready" ? "waiting"
        : Bridge.sessions.length === 0 ? "none"
        : Bridge.tabCount === 0 ? "empty"
        : built.count === 0 ? "nomatch" : "list"

    onActiveChanged: if (active) reset()
    Component.onCompleted: if (active) reset()
    function reset() {
        search.text = ""
        filter = ""
        settings = false
        trouble = ""
        pending = 0
        searchFolds = ({})
        untouched = true
        selectFirst()
        list.positionViewAtBeginning()
        Bridge.checkLink()
    }

    function selectFirst() {
        var i = Rows.step(rows, -1, 1)
        selected = i === -1 ? "" : rows[i].key
        if (i !== -1) untouched = false
        lastIndex = Math.max(0, i)
        gate.reset()
    }
    function move(direction, times) {
        var i = Rows.indexOfKey(rows, selected)
        // Nothing selected: the tab closed: carry on from where it was.
        if (i === -1) i = direction > 0 ? lastIndex - 1 : Math.min(lastIndex, rows.length)
        var landed = -1
        for (let n = 0; n < (times || 1); n++) {
            let next = Rows.step(rows, i, direction)
            if (next === -1) break
            i = landed = next
        }
        if (landed === -1) return
        select(landed)
        // Show the header too when arriving at the first tab of a group.
        if (landed > 0 && rows[landed - 1].kind === "group") list.positionViewAtIndex(landed - 1, ListView.Contain)
        list.positionViewAtIndex(landed, ListView.Contain)
        gate.reset()
    }
    function select(index) { selected = rows[index].key; lastIndex = index }

    // Live updates never move the selection. If the selected tab is gone,
    // nothing is selected, so Enter cannot open a neighbour by accident.
    onRowsChanged: {
        var i = Rows.indexOfKey(rows, selected)
        if (i !== -1) lastIndex = i
        else selected = ""
        if (untouched) selectFirst()  // opened before the tabs arrived
        if (filter && !Bridge.sessions.some(function (s) { return s.key === root.filter })) filter = ""
    }

    // --- switching --------------------------------------------------------------

    function go(row) {
        if (!row || row.kind !== "tab" || switching) return
        trouble = ""
        target = { session: row.session, tab: row.tab.id, title: row.tab.title }
        send()
    }
    function send() {
        trouble = ""
        pending = Bridge.activate(target.session, target.tab)
        if (pending) overdue.restart()
        else trouble = "offline"
    }
    // Closing and muting answer in the footer only when they fail.
    property int acting: 0
    function act(kind, row) {
        if (!row || row.kind !== "tab") return
        trouble = ""
        if (row.can.indexOf(kind) === -1) { trouble = "act-update"; return }
        acting = kind === "close" ? Bridge.closeTab(row.session, row.tab.id)
                                  : Bridge.muteTab(row.session, row.tab.id, !row.tab.muted)
        if (!acting) trouble = "act-offline"
    }
    function playPause(row) {
        var player = row && row.kind === "tab" ? Bridge.playerFor(row.tab) : null
        if (player) player.togglePlaying()
    }
    Timer { id: overdue; interval: 6000; onTriggered: { root.pending = 0; root.trouble = "timeout" } }
    Connections {
        target: Bridge
        function onActed(request, ok, code) {
            if (request !== root.acting) return
            root.acting = 0
            if (!ok) root.trouble = "act-" + (code || "error")
        }
        function onSwitched(request, ok, code) {
            if (request !== root.pending) return
            overdue.stop()
            // On success the panel closes while it is still stepping aside,
            // so it never holds the keyboard again.
            if (ok) root.dismiss()
            else root.trouble = code || "error"
            root.pending = 0
        }
        function onPhaseChanged() {
            if (Bridge.phase !== "ready") root.untouched = true
            if (Bridge.phase === "ready" || !root.pending) return
            overdue.stop()
            root.pending = 0
            root.trouble = "offline"
        }
    }
    readonly property string troubleText: ({
        gone: "That tab was just closed.",
        offline: "That Chrome profile disconnected.",
        blocked: "The tab is ready, but its window did not come to the front.",
        timeout: "Chrome did not answer in time.",
        "act-update": "Update the ADHTab extension in that profile to close or mute tabs from here.",
        "act-gone": "That tab was already closed.",
        "act-offline": "That Chrome profile disconnected.",
        "act-timeout": "Chrome did not answer in time."
    })[trouble] || (trouble.indexOf("act-") === 0 ? "Chrome could not do that." : "Chrome could not switch to that tab.")

    // --- folding ------------------------------------------------------------------

    function fold(key) {
        var from = narrowed ? searchFolds : Bridge.collapsed
        var next = ({})
        for (let k in from) if (from[k]) next[k] = true
        if (next[key]) delete next[key]
        else next[key] = true
        if (narrowed) searchFolds = next
        else Bridge.remember("collapsed", next)
    }
    function foldAll() {
        var next = ({})
        if (!allFolded) Bridge.sessions.forEach(function (s) { next[s.key] = true })
        Bridge.remember("collapsed", next)
        list.positionViewAtBeginning()
        if (allFolded) selected = ""
        else selectFirst()
    }

    // --- keys ---------------------------------------------------------------------

    function handleKey(event) {
        var ctrl = event.modifiers & Qt.ControlModifier
        if (event.key === Qt.Key_Escape) {
            if (settings) { settings = false; search.focusInput() }
            else if (trouble) trouble = ""
            else if (search.text.length > 0) { search.clear(); search.focusInput() }
            else root.dismiss()
        } else if (settings) return
        else if (event.key === Qt.Key_Down || (ctrl && (event.key === Qt.Key_N || event.key === Qt.Key_J))) move(1)
        else if (event.key === Qt.Key_Up || (ctrl && (event.key === Qt.Key_P || event.key === Qt.Key_K))) move(-1)
        else if (event.key === Qt.Key_PageDown) move(1, 8)
        else if (event.key === Qt.Key_PageUp) move(-1, 8)
        else if (ctrl && event.key === Qt.Key_W) { if (!event.isAutoRepeat) act("close", rowOf[selected]) }
        else if (ctrl && event.key === Qt.Key_M) { if (!event.isAutoRepeat) act("mute", rowOf[selected]) }
        else if (ctrl && event.key === Qt.Key_Space) { if (!event.isAutoRepeat) playPause(rowOf[selected]) }
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (!event.isAutoRepeat) go(rowOf[selected])
        } else if (event.key === Qt.Key_Slash && !ctrl && (search.text.length === 0 || !search.input.activeFocus)) search.focusInput()
        else if (!search.input.activeFocus && !ctrl && !(event.modifiers & (Qt.AltModifier | Qt.MetaModifier))
                 && event.text.length === 1 && event.text > " ") {
            // Typing always searches, wherever Tab has wandered.
            search.focusInput()
            search.input.insert(search.input.length, event.text)
        } else return
        event.accepted = true
    }
    Keys.onPressed: function (event) { handleKey(event) }

    // --- layout ---------------------------------------------------------------------

    readonly property real inset: Commons.Style.space(16)
    readonly property real tabHeight: Commons.Style.space(Bridge.compact ? 27 : 32)
    readonly property real groupHeight: Commons.Style.space(Bridge.compact ? 32 : 38)
    readonly property real listHeight: {
        var total = 0
        for (let i = 0; i < rows.length; i++) total += rows[i].kind === "group" ? groupHeight : tabHeight
        return total + Commons.Style.space(6)
    }
    readonly property real chrome: upper.height + footer.height
    readonly property real naturalBody: view === "list" ? listHeight : view === "settings" ? settingsLoader.implicitHeight : Commons.Style.space(224)
    property real tallestBody: 0
    onNaturalBodyChanged: tallestBody = Math.max(steady && searching ? tallestBody : 0, naturalBody)
    readonly property real bodyHeight: Math.max(Commons.Style.space(80), Math.min(limit - chrome, steady ? tallestBody : naturalBody))
    implicitHeight: chrome + bodyHeight

    Column {
        id: upper
        width: parent.width
        topPadding: Commons.Style.space(13)

        Item {
            id: header
            x: root.inset
            width: parent.width - root.inset * 2
            height: Commons.Style.space(28)

            Mark { id: mark; size: Commons.Style.space(29); anchors.verticalCenter: parent.verticalCenter; anchors.left: parent.left }
            Label {
                id: brand
                anchors { left: mark.right; leftMargin: Commons.Style.space(9); verticalCenter: parent.verticalCenter }
                text: "ADHTab"
                font.pixelSize: Commons.Style.space(18)
                font.bold: true
                elide: Text.ElideNone
            }
            Rectangle {
                id: bar
                visible: totals.text !== ""
                anchors { left: brand.right; leftMargin: Commons.Style.space(13); verticalCenter: parent.verticalCenter }
                width: 1; height: Commons.Style.space(17); color: Look.outline
            }
            Label {
                id: totals
                anchors { left: bar.right; leftMargin: Commons.Style.space(13); right: tools.left; rightMargin: Commons.Style.space(8); verticalCenter: parent.verticalCenter }
                readonly property int people: Bridge.sessions.length
                text: people === 0 ? "" : Bridge.tabCount + (Bridge.tabCount === 1 ? " tab" : " tabs") + " · " + people + (people === 1 ? " profile" : " profiles")
                color: Look.soft
            }
            Row {
                id: tools
                anchors { right: parent.right; rightMargin: -Commons.Style.space(5); verticalCenter: parent.verticalCenter }
                spacing: Commons.Style.space(4)
                IconPress {
                    visible: Bridge.sessions.length > 0 && !root.settings
                    enabledPress: !root.narrowed
                    opacity: root.narrowed ? 0.4 : 1
                    glyph: root.allFolded ? Look.glyph.plus : Look.glyph.minus
                    name: root.allFolded ? "Expand all profiles" : "Collapse all profiles"
                    onPressed: root.foldAll()
                }
                IconPress {
                    glyph: root.settings ? Look.glyph.close : Look.glyph.gear
                    name: root.settings ? "Close settings" : "Settings"
                    onPressed: { root.settings = !root.settings; if (!root.settings) search.focusInput(); else Bridge.checkLink() }
                }
            }
        }
        Item { width: 1; height: Commons.Style.space(11) }

        SearchField {
            id: search
            x: root.inset
            width: parent.width - root.inset * 2
            visible: !root.settings
            onEdited: {
                if (!root.searching) root.searchFolds = ({})
                root.trouble = ""
                root.selectFirst()
                list.positionViewAtBeginning()
            }
            onKey: function (event) { root.handleKey(event) }
        }
        Item { width: 1; height: Commons.Style.space(11); visible: chips.visible }

        // One profile needs no filter.
        Chips {
            id: chips
            x: root.inset
            width: parent.width - root.inset * 2
            visible: !root.settings && Bridge.sessions.length > 1
            current: root.filter
            onPicked: function (key) {
                root.searchFolds = ({})
                root.filter = key
                root.selectFirst()
                list.positionViewAtBeginning()
            }
        }
        Item { width: 1; height: Commons.Style.space(11) }
        Rectangle { x: root.inset; width: parent.width - root.inset * 2; height: 1; color: Look.line }
    }

    Item {
        id: body
        anchors { top: upper.bottom; left: parent.left; right: parent.right }
        height: root.bodyHeight

        ListView {
            id: list
            anchors.fill: parent
            visible: root.view === "list"
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            topMargin: 0
            bottomMargin: Commons.Style.space(6)
            cacheBuffer: 400
            // Keys, not objects: a title change repaints its row and nothing
            // else is rebuilt or moved.
            model: ScriptModel { values: root.rows.map(function (r) { return r.key }) }
            delegate: Loader {
                id: slot
                required property string modelData
                required property int index
                readonly property var row: root.rowOf[modelData] || null
                width: ListView.view.width
                height: modelData.charAt(0) === "g" ? root.groupHeight : root.tabHeight
                sourceComponent: modelData.charAt(0) === "g" ? groupRow : tabRow
                Component {
                    id: groupRow
                    GroupRow { row: slot.row; inset: root.inset; single: Bridge.sessions.length === 1; onToggled: root.fold(slot.row.group) }
                }
                Component {
                    id: tabRow
                    TabRow {
                        row: slot.row
                        inset: root.inset
                        words: root.words
                        selected: root.selected === slot.modelData
                        waiting: root.switching && selected
                        onHovered: function (item, mouse) {
                            if (gate.moved(item, mouse) && root.selected !== slot.modelData) root.select(slot.index)
                        }
                        onChosen: { root.select(slot.index); root.go(slot.row) }
                        onCloseTab: root.act("close", slot.row)
                        onToggleMute: root.act("mute", slot.row)
                    }
                }
            }
            Ui.PointerMoveGate { id: gate; referenceItem: body }
            Ui.WheelScroll { flickable: list; stepHeight: root.tabHeight; gate: gate }
        }
        Rectangle {
            readonly property real span: Math.max(1, root.listHeight)
            visible: root.view === "list" && root.listHeight > list.height + 1
            anchors { right: parent.right; rightMargin: Commons.Style.space(3) }
            width: Commons.Style.space(3)
            radius: width / 2
            color: Look.outline
            height: Math.max(Commons.Style.space(24), list.height * list.height / span)
            y: (list.height - height) * Math.max(0, Math.min(1, (list.contentY - list.originY) / Math.max(1, list.contentHeight + list.bottomMargin - list.height)))
        }

        Loader {
            id: settingsLoader
            active: root.settings
            anchors.fill: parent
            sourceComponent: SettingsView { inset: root.inset }
        }
        Loader {
            anchors.fill: parent
            active: ["waiting", "none", "empty", "nomatch"].indexOf(root.view) !== -1
            sourceComponent: EmptyState {
                view: root.view
                query: search.text.trim()
                inset: root.inset
                onAct: {
                    if (root.view === "nomatch") { root.filter = ""; search.clear(); search.focusInput() }
                    else root.settings = true
                }
                filtered: root.filter !== ""
            }
        }
    }

    Item {
        id: footer
        anchors { top: body.bottom; left: parent.left; right: parent.right }
        height: Commons.Style.space(40)
        Rectangle { x: root.inset; width: parent.width - root.inset * 2; height: 1; color: Look.line }

        // A failed switch speaks here, where the eye already is.
        Item {
            anchors { fill: parent; leftMargin: root.inset; rightMargin: root.inset }
            visible: root.trouble !== ""
            Label { id: alert; anchors.verticalCenter: parent.verticalCenter; text: Look.glyph.alert; color: Commons.Color.urgent; font.pixelSize: Commons.Style.space(16); elide: Text.ElideNone }
            Label {
                anchors { left: alert.right; leftMargin: Commons.Style.space(8); right: again.visible ? again.left : parent.right; rightMargin: Commons.Style.space(8); verticalCenter: parent.verticalCenter }
                text: root.troubleText
                wrapMode: Text.WordWrap
                maximumLineCount: 2
                font.pixelSize: Commons.Style.font.bodySmall
                Accessible.role: Accessible.AlertMessage
                Accessible.name: text
            }
            TextPress {
                id: again
                visible: root.trouble === "blocked" || root.trouble === "timeout" || root.trouble === "error"
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                implicitHeight: Commons.Style.space(26)
                text: "Try again"
                strong: true
                onPressed: root.send()
            }
        }
        Row {
            anchors.centerIn: parent
            visible: root.trouble === "" && root.view === "list"
            spacing: Commons.Style.space(22)
            Row {
                spacing: Commons.Style.space(6)
                KeyCap { text: Look.glyph.up; glyph: true }
                KeyCap { text: Look.glyph.arrow; glyph: true }
                Label { text: "Navigate"; color: Look.soft; height: parent.height; leftPadding: Commons.Style.space(2); elide: Text.ElideNone }
            }
            Row {
                spacing: Commons.Style.space(6)
                KeyCap { text: Look.glyph.enter; glyph: true }
                Label { text: "Switch tab"; color: Look.soft; height: parent.height; leftPadding: Commons.Style.space(2); elide: Text.ElideNone }
            }
            Row {
                spacing: Commons.Style.space(6)
                KeyCap { text: "Esc" }
                Label { text: root.searching ? "Clear" : "Close"; color: Look.soft; height: parent.height; leftPadding: Commons.Style.space(2); elide: Text.ElideNone }
            }
        }
        Row {
            anchors.centerIn: parent
            visible: root.trouble === "" && root.view !== "list"
            spacing: Commons.Style.space(6)
            KeyCap { text: "Esc" }
            Label { text: root.settings ? "Back" : root.searching ? "Clear" : "Close"; color: Look.soft; height: parent.height; leftPadding: Commons.Style.space(2); elide: Text.ElideNone }
        }
    }
}
