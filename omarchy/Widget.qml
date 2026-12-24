import QtQuick
import Quickshell
import Quickshell.Io

Item {
    id: root

    // Omarchy's host injects the scoped PluginBarApi into this property.
    property QtObject bar: null
    property string moduleName: "antonvice.pelagia"
    property string fixedEdge: "center"
    property bool inTraySection: false
    property bool acceptsUnderFullscreen: true
    property bool underFullscreen: false
    readonly property bool vertical: bar ? bar.vertical : false
    readonly property color barForeground: bar ? bar.barForeground : "#c4ffe4"

    implicitWidth: label.implicitWidth + (vertical ? 8 : 16)
    implicitHeight: label.implicitHeight + 8

    Text {
        id: label
        anchors.centerIn: parent
        text: root.vertical ? "◈" : "◈  PELAGIA"
        font.pixelSize: 12
        font.family: root.bar && root.bar.fontFamily ? root.bar.fontFamily : "sans-serif"
        color: root.barForeground
        opacity: mouse.containsMouse ? 1.0 : 0.86
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        enabled: !root.underFullscreen
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onClicked: function(event) {
            if (!command.running) {
                command.command = [Quickshell.env("HOME") + "/.local/bin/pelagia", "control", event.button === Qt.RightButton ? "cycle" : "toggle"]
                command.running = true
            }
        }
    }

    Process { id: command }
}
