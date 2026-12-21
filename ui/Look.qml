pragma Singleton
import QtQuick
import qs.Commons as Commons

// ADHTab's colours and sizes, all taken from the theme in use. The mockups'
// navy and blue are what Tokyo Night gives here, not something hardcoded.
QtObject {
    readonly property color surface: Commons.Color.popups.background
    // The theme's text colour, a step firmer: titles are what you scan for.
    readonly property color text: Commons.Util.mix(Commons.Color.popups.text, Qt.color(dark ? "#ffffff" : "#000000"), 0.4)
    readonly property color accent: Commons.Color.accent
    readonly property bool dark: Commons.Util.luminance(surface) < 0.4

    readonly property color soft: Commons.Util.alpha(text, dark ? 0.72 : 0.76)
    readonly property color faint: Commons.Util.alpha(text, dark ? 0.58 : 0.68)
    readonly property color line: Commons.Util.alpha(text, dark ? 0.13 : 0.16)
    readonly property color hairline: Commons.Util.alpha(text, dark ? 0.07 : 0.09)
    readonly property color control: Commons.Util.alpha(text, dark ? 0.045 : 0.05)
    readonly property color outline: Commons.Util.alpha(text, dark ? 0.26 : 0.32)
    // The panel's own edge: one quiet slate line in every theme.
    readonly property color edge: Commons.Util.mix(surface, Commons.Util.mix(text, accent, 0.45), dark ? 0.42 : 0.5)
    readonly property color hover: Commons.Util.alpha(text, 0.08)
    readonly property color selected: Commons.Util.alpha(accent, dark ? 0.32 : 0.22)
    readonly property color match: Commons.Util.alpha(accent, dark ? 0.5 : 0.36)
    // Whichever of the two reads better (WCAG contrast).
    readonly property color ink: contrast(accent, "#0b1020") > contrast(accent, "#ffffff") * 1.15 ? "#0b1020" : "#ffffff"
    function contrast(a, b) {
        var x = Commons.Util.luminance(Qt.color(a)), y = Commons.Util.luminance(Qt.color(b))
        return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05)
    }

    readonly property string font: Commons.Style.font.family
    readonly property bool rounded: Commons.Style.cornerRadius > 0
    function radius(px) { return rounded ? Math.min(px, Math.max(3, Commons.Style.cornerRadius)) : 0 }

    // Profile colours. The names are what the extension stores.
    readonly property var profiles: ({
        blue: "#74b0ff", lavender: "#b492ff", mint: "#8cf0c9", coral: "#ff9a85",
        amber: "#f7c767", pink: "#ff9fd0", cyan: "#7fdcf0", slate: "#aab4cf"
    })
    function profile(name) { return profiles[name] || profiles.slate }

    readonly property var glyph: ({
        search: "\u{f0349}", close: "\u{f0156}", gear: "\u{f08bb}", minus: "\u{f0374}", plus: "\u{f0415}",
        down: "\u{f0140}", right: "\u{f0142}", back: "\u{f0141}", sound: "\u{f057e}", muted: "\u{f0581}",
        pin: "\u{f0403}", web: "\u{f059f}", enter: "\u{f0311}", up: "\u{f005d}", arrow: "\u{f0045}",
        alert: "\u{f0026}", check: "\u{f012c}", link: "\u{f0337}", copy: "\u{f018f}", edit: "\u{f03eb}",
        play: "\u{f040a}", pause: "\u{f03e4}", shut: "\u{f0156}"
    })
}
