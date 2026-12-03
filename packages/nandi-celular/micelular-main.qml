/*
 * NandiOS "Mi celular" panel widget: the Windows 11 Phone Link pane, next to
 * the start button. Phone data (name, battery, notifications) comes from
 * KDE Connect's QML module, so it works whenever KDE Connect sees the phone;
 * screen and photos open nandi-celular (adb + scrcpy).
 */
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs as QtDialogs

import org.kde.kdeconnect as KDEConnect
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    // ---------------------------------------------------------------- data
    KDEConnect.DevicesModel {
        id: devices
        displayFilter: KDEConnect.DevicesModel.Paired | KDEConnect.DevicesModel.Reachable
    }

    property string deviceId: ""
    property string deviceName: ""
    readonly property bool connected: deviceId !== ""

    // The first paired and reachable phone
    Repeater {
        model: devices
        delegate: Item {
            required property int index
            required property var model
            Component.onCompleted: if (index === 0) { root.deviceId = model.deviceId; root.deviceName = model.name }
            Component.onDestruction: if (index === 0) { root.deviceId = ""; root.deviceName = "" }
        }
    }

    readonly property KDEConnect.DeviceDbusInterface device:
        connected ? KDEConnect.DeviceDbusInterfaceFactory.create(deviceId) : null

    // PluginChecker only looks when it is created or the plugins change; the
    // phone shows up later, so look again when it does.
    KDEConnect.PluginChecker {
        id: batteryChecker
        pluginName: "battery"
        device: root.device
        onDeviceChanged: pluginsChanged()
    }
    readonly property KDEConnect.BatteryDbusInterface battery:
        batteryChecker.available ? KDEConnect.DeviceBatteryDbusInterfaceFactory.create(deviceId) : null
    readonly property int charge: battery?.charge ?? -1
    readonly property bool charging: battery?.isCharging ?? false

    KDEConnect.PluginChecker {
        id: shareChecker
        pluginName: "share"
        device: root.device
        onDeviceChanged: pluginsChanged()
    }
    readonly property KDEConnect.ShareDbusInterface share:
        shareChecker.available ? KDEConnect.ShareDbusInterfaceFactory.create(deviceId) : null

    // KDE Connect names the phone after its model ("SM-F946B"). Mi celular
    // records the name the owner gave it ("Z Fold5 de Ana") by model.
    property string friendlyName: ""
    readonly property string shownName: friendlyName || deviceName
    onDeviceNameChanged: {
        friendlyName = "";
        if (deviceName)
            namer.connectSource("awk -F'\t' -v m='" + deviceName.replace(/'/g, "")
                + "' '$1 == m { print $2; exit }' \"$HOME/.local/state/nandi-celular/names\"");
    }
    P5Support.DataSource {
        id: namer
        engine: "executable"
        onNewData: (source, data) => {
            const name = (data["stdout"] || "").trim();
            if (name) root.friendlyName = name;
            disconnectSource(source);
        }
    }

    readonly property string statusText: {
        if (!connected) return "No conectado";
        let parts = ["Conectado"];
        if (charge > -1) parts.push("Batería " + charge + " %" + (charging ? " (cargando)" : ""));
        return parts.join(" · ");
    }

    // Run a program (nandi-celular, kdeconnect-sms)
    P5Support.DataSource {
        id: runner
        engine: "executable"
        onNewData: (source) => disconnectSource(source)
    }
    function run(command) {
        runner.connectSource(command);
        root.expanded = false;
    }

    QtDialogs.FileDialog {
        id: fileDialog
        title: "Elegí los archivos para enviar al celular"
        fileMode: QtDialogs.FileDialog.OpenFiles
        onAccepted: if (root.share) root.share.shareUrls(selectedFiles)
    }

    // --------------------------------------------------------- appearance
    Plasmoid.icon: "smartphone"
    Plasmoid.title: "Mi celular"
    toolTipMainText: connected ? shownName : "Mi celular"
    toolTipSubText: connected ? statusText : "Hacé clic para conectar tu celular"
    // Icon in the panel; the whole pane on the desktop or in its own window
    preferredRepresentation: Plasmoid.formFactor === PlasmaCore.Types.Planar
        ? fullRepresentation : compactRepresentation

    compactRepresentation: MouseArea {
        hoverEnabled: true
        onClicked: root.expanded = !root.expanded
        Kirigami.Icon {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.smallSpacing
            source: "smartphone"
            active: parent.containsMouse
            opacity: root.connected ? 1.0 : 0.55
        }
        // small gold dot when the phone is connected
        Rectangle {
            visible: root.connected
            width: Kirigami.Units.smallSpacing * 2
            height: width
            radius: width / 2
            color: Kirigami.Theme.highlightColor
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: Kirigami.Units.smallSpacing
        }
    }

    fullRepresentation: PlasmaExtras.Representation {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 24
        Layout.preferredHeight: Kirigami.Units.gridUnit * 30
        Layout.minimumWidth: Kirigami.Units.gridUnit * 20

        header: PlasmaExtras.PlasmoidHeading {
            RowLayout {
                anchors.fill: parent
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Icon {
                    source: "smartphone"
                    Layout.preferredWidth: Kirigami.Units.iconSizes.large
                    Layout.preferredHeight: Kirigami.Units.iconSizes.large
                }
                ColumnLayout {
                    spacing: 0
                    Layout.fillWidth: true
                    Kirigami.Heading {
                        level: 3
                        text: root.connected ? root.shownName : "Mi celular"
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    PlasmaComponents.Label {
                        text: root.statusText
                        opacity: 0.7
                        Layout.fillWidth: true
                    }
                }
            }
        }

        ColumnLayout {
            anchors.fill: parent
            spacing: Kirigami.Units.largeSpacing

            // Not connected: one clear way forward
            ColumnLayout {
                visible: !root.connected
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: Kirigami.Units.largeSpacing
                Item { Layout.fillHeight: true }
                PlasmaComponents.Label {
                    text: "Tu celular no está conectado.\nVinculalo una sola vez y aparece acá solo."
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
                PlasmaComponents.Button {
                    text: "Conectar mi celular"
                    icon.name: "smartphone"
                    Layout.alignment: Qt.AlignHCenter
                    onClicked: root.run("nandi-celular")
                }
                Item { Layout.fillHeight: true }
            }

            // Connected: big tiles, like Phone Link
            GridLayout {
                visible: root.connected
                columns: 2
                rowSpacing: Kirigami.Units.smallSpacing
                columnSpacing: Kirigami.Units.smallSpacing
                Layout.fillWidth: true

                component Tile: PlasmaComponents.Button {
                    display: PlasmaComponents.AbstractButton.TextUnderIcon
                    icon.width: Kirigami.Units.iconSizes.medium
                    icon.height: Kirigami.Units.iconSizes.medium
                    Layout.fillWidth: true
                    Layout.preferredHeight: Kirigami.Units.gridUnit * 4
                }
                Tile {
                    text: "Ver y manejar"
                    icon.name: "video-display"
                    onClicked: root.run("nandi-celular --screen")
                }
                Tile {
                    text: "Fotos"
                    icon.name: "folder-pictures"
                    onClicked: root.run("nandi-celular --photos")
                }
                Tile {
                    text: "Enviar archivos"
                    icon.name: "document-send"
                    enabled: root.share !== null
                    onClicked: { root.expanded = false; fileDialog.open() }
                }
                Tile {
                    text: "Mensajes"
                    icon.name: "mail-message"
                    onClicked: root.run("kdeconnect-sms --device " + root.deviceId)
                }
            }

            Kirigami.Heading {
                visible: root.connected
                level: 4
                text: notifications.count > 0 ? "Notificaciones" : "Sin notificaciones nuevas"
                opacity: notifications.count > 0 ? 1 : 0.6
            }

            ListView {
                visible: root.connected
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: Kirigami.Units.smallSpacing
                model: KDEConnect.NotificationsModel {
                    id: notifications
                    deviceId: root.deviceId
                }
                delegate: RowLayout {
                    id: note
                    required property var model
                    width: ListView.view.width
                    spacing: Kirigami.Units.largeSpacing
                    Kirigami.Icon {
                        source: note.model.appIcon
                        fallback: "preferences-desktop-notification"
                        Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                        Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                        Layout.alignment: Qt.AlignTop
                    }
                    ColumnLayout {
                        spacing: 0
                        Layout.fillWidth: true
                        PlasmaComponents.Label {
                            text: note.model.appName + (note.model.title ? " · " + note.model.title : "")
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                        PlasmaComponents.Label {
                            text: note.model.notitext
                            wrapMode: Text.WordWrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            opacity: 0.8
                            Layout.fillWidth: true
                        }
                    }
                    PlasmaComponents.ToolButton {
                        visible: note.model.dismissable
                        icon.name: "window-close"
                        Layout.alignment: Qt.AlignTop
                        onClicked: note.model.dbusInterface.dismiss()
                        PlasmaComponents.ToolTip.text: "Descartar"
                    }
                }
            }

            PlasmaComponents.Button {
                text: "Abrir Mi celular"
                icon.name: "smartphone"
                Layout.alignment: Qt.AlignRight
                onClicked: root.run("nandi-celular")
            }
        }
    }
}
