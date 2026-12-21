pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import "Rows.js" as Rows

// The widget's side of the broker: live sessions, switch requests, and the
// panel's few remembered choices. One instance serves every monitor.
Singleton {
    id: root

    // "starting" until the first full list, then "ready"; "lost" while the
    // broker is away. Sessions are only ever filled while it is "ready".
    property string phase: "starting"
    property var sessions: []
    readonly property int tabCount: {
        var n = 0
        for (let i = 0; i < sessions.length; i++) n += sessions[i].tabs.length
        return n
    }

    readonly property string home: Quickshell.env("HOME")
    readonly property string pluginDir: decodeURIComponent(String(Qt.resolvedUrl("..")).replace(/^file:\/\//, "")).replace(/\/$/, "")
    readonly property string runtimeDir: Quickshell.env("ADHTAB_RUNTIME_DIR") || Quickshell.env("XDG_RUNTIME_DIR") + "/adhtab"

    signal switched(int request, bool ok, string code)

    property var live: ({})
    property int nextRequest: 1

    function send(message) {
        if (!socket.connected) return false
        socket.write(JSON.stringify(message) + "\n")
        socket.flush()
        return true
    }

    // Returns a request number, or 0 when there is nobody to ask.
    function activate(session, tab) {
        var request = nextRequest++
        return send({ t: "activate", req: request, session: session, tab: tab }) ? request : 0
    }
    function openProfileOptions(session) { send({ t: "options", session: session }) }

    function receive(line) {
        var message
        try { message = JSON.parse(line) } catch (e) { return }
        switch (message.t) {
        case "session":
            live[message.id] = Rows.prepare(message)
            if (phase === "ready") publish()
            break
        case "gone":
            delete live[message.id]
            if (phase === "ready") publish()
            break
        case "ready":
            phase = "ready"
            publish()
            break
        case "result":
            switched(message.req, message.ok === true, String(message.code || ""))
            break
        }
    }
    function publish() {
        sessions = Rows.order(Object.keys(live).map(function (id) { return live[id] }))
    }

    // --- connection ----------------------------------------------------------

    property int attempts: 0

    Socket {
        id: socket
        path: root.runtimeDir + "/broker.sock"
        parser: SplitParser { onRead: function (line) { root.receive(line) } }
        onConnectedChanged: {
            if (connected) {
                root.attempts = 0
                root.live = ({})
                root.send({ t: "attach", v: 1, role: "ui", hypr: Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE") || "" })
            } else {
                // Nothing here is a live target any more.
                root.live = ({})
                root.sessions = []
                if (root.phase === "ready") root.phase = "lost"
                retry.restart()
            }
        }
        onError: retry.restart()
    }
    Timer {
        id: retry
        interval: Math.min(30000, 250 * Math.pow(2, root.attempts))
        onTriggered: { root.attempts++; starter.running = true }
    }
    // Returns as soon as a broker is listening, starting one if needed.
    Process {
        id: starter
        running: true
        command: ["/usr/bin/python3", "-EsB", root.pluginDir + "/host/adhtab_broker.py", "--ensure"]
        onExited: function (code) {
            if (code === 0) socket.connected = true
            else retry.restart()
        }
    }

    // --- the Chrome side of the setup ------------------------------------------

    property var link: null // `adhtab status --json`, null until first asked
    property string linkError: ""
    readonly property string extensionDir: pluginDir + "/browser/extension"

    function checkLink() { statusProc.running = true }
    function connectChrome() { linkError = ""; installProc.running = true }

    Process {
        id: statusProc
        command: [root.pluginDir + "/bin/adhtab", "status", "--json"]
        stdout: StdioCollector { onStreamFinished: { try { root.link = JSON.parse(text) } catch (e) { } } }
    }
    Process {
        id: installProc
        command: [root.pluginDir + "/bin/adhtab", "install"]
        stderr: StdioCollector { onStreamFinished: root.linkError = text.trim().replace(/^adhtab: /, "") }
        onExited: root.checkLink()
    }

    // --- remembered choices -------------------------------------------------------

    property bool showDomains: true
    property bool showCount: true
    property bool compact: false
    property var collapsed: ({})
    property bool restored: false

    function remember(key, value) { root[key] = value; saveSoon.restart() }

    Timer {
        id: saveSoon
        interval: 200
        onTriggered: stateFile.setText(JSON.stringify({
            showDomains: root.showDomains, showCount: root.showCount, compact: root.compact, collapsed: root.collapsed
        }, null, 2) + "\n")
    }
    FileView {
        id: stateFile
        path: (Quickshell.env("XDG_STATE_HOME") || root.home + "/.local/state") + "/adhtab/panel.json"
        printErrors: false
        atomicWrites: true
        onLoaded: {
            var saved
            try { saved = JSON.parse(text()) } catch (e) { return }
            if (!saved || typeof saved !== "object" || root.restored) return
            root.restored = true
            root.showDomains = saved.showDomains !== false
            root.showCount = saved.showCount !== false
            root.compact = saved.compact === true
            if (saved.collapsed && typeof saved.collapsed === "object") root.collapsed = saved.collapsed
        }
    }
}
