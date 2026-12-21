import QtQuick
import QtQuick.Shapes

// The ADHTab mark: two overlapping tabs, drawn on a 32 unit grid.
Item {
    id: root
    property real size: 24
    property color back: Look.accent
    property color front: Qt.lighter(Look.accent, 1.18)
    property real stroke: 2.5
    implicitWidth: size
    implicitHeight: size
    Shape {
        width: 32; height: 32
        scale: root.size / 32
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: root.back; strokeWidth: root.stroke; fillColor: "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            PathSvg { path: "M8.2 19.6 H6.2 a3 3 0 0 1 -3 -3.3 l.8 -8 a3.5 3.5 0 0 1 3.5 -3.2 h11.7 a3 3 0 0 1 3 3.3 l-.1 1" }
        }
        ShapePath {
            strokeColor: root.front; strokeWidth: root.stroke; fillColor: "transparent"
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: "M13.4 11.8 h12.4 a3 3 0 0 1 3 3.3 l-.8 8.2 a3.5 3.5 0 0 1 -3.5 3.2 h-12.3 a3 3 0 0 1 -3 -3.3 l.8 -8.2 a3.5 3.5 0 0 1 3.4 -3.2 z" }
        }
    }
}
