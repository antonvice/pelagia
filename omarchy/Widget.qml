import QtQuick
import Quickshell
import Quickshell.Io

Item {
    id: root
    property string omarchyPath: ""
    property var shell
    property var manifest
    property var pluginRegistry
    property var barWidgetRegistry
    implicitWidth: label.implicitWidth + 16
    implicitHeight: label.implicitHeight + 8
    Text {
        id: label
        anchors.centerIn: parent
        text: "◈  PELAGIA"
        font.pixelSize: 12
        color: mouse.containsMouse ? "#c4ffe4" : "#70bd98"
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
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
