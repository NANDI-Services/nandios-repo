/*
 * The phone, on the right of the NandiOS start menu (Windows 11 Phone Link).
 * Name, battery, notifications and file sharing come from KDE Connect's QML
 * module; screen and photos open nandi-celular (adb + scrcpy).
 * See docs/17-mi-celular.md.
 */
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs as QtDialogs

import org.kde.kdeconnect as KDEConnect
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.plasma5support as P5Support

ColumnLayout {
    id: pane
    spacing: Kirigami.Units.largeSpacing

    signal done()   // an action started: the menu closes

    // ------------------------------------------------------------ data
    KDEConnect.DevicesModel {
        id: devices
        displayFilter: KDEConnect.DevicesModel.Paired | KDEConnect.DevicesModel.Reachable
    }

    property string deviceId: ""
    property string deviceName: ""
    readonly property bool connected: deviceId !== ""

    // The first phone that is really paired AND reachable. The model's
    // "Paired | Reachable" filter means "either": in the live ISO it listed a
    // phone that was only on the same network, never paired. So each device's
    // own isPaired/isReachable decide.
    Repeater {
        model: devices
        delegate: Item {
            id: candidate
            required property var model
            readonly property KDEConnect.DeviceDbusInterface dev:
                KDEConnect.DeviceDbusInterfaceFactory.create(model.deviceId)
            readonly property bool usable: dev !== null && dev.isPaired && dev.isReachable
            function sync() {
                if (usable && pane.deviceId === "") {
                    pane.deviceId = model.deviceId;
                    pane.deviceName = model.name;
                } else if (!usable && pane.deviceId === model.deviceId) {
                    pane.deviceId = "";
                    pane.deviceName = "";
                }
            }
            onUsableChanged: sync()
            Component.onCompleted: sync()
            Component.onDestruction: if (pane.deviceId === model.deviceId) { pane.deviceId = ""; pane.deviceName = "" }
        }
    }

    readonly property KDEConnect.DeviceDbusInterface device:
        connected ? KDEConnect.DeviceDbusInterfaceFactory.create(deviceId) : null

    // PluginChecker looks only when created or when plugins change; the phone
    // appears later, so look again then (otherwise: no battery, no sharing).
    KDEConnect.PluginChecker {
        id: batteryChecker
        pluginName: "battery"
        device: pane.device
        onDeviceChanged: pluginsChanged()
    }
    readonly property KDEConnect.BatteryDbusInterface battery:
        batteryChecker.available ? KDEConnect.DeviceBatteryDbusInterfaceFactory.create(deviceId) : null
    readonly property int charge: battery?.charge ?? -1
    readonly property bool charging: battery?.isCharging ?? false

    KDEConnect.PluginChecker {
        id: shareChecker
        pluginName: "share"
        device: pane.device
        onDeviceChanged: pluginsChanged()
    }
    readonly property KDEConnect.ShareDbusInterface share:
        shareChecker.available ? KDEConnect.ShareDbusInterfaceFactory.create(deviceId) : null

    // KDE Connect knows the phone by model ("SM-F946B"); Mi celular records
    // the owner's name for it ("Z Fold5 de Ana").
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
            if (name) pane.friendlyName = name;
            disconnectSource(source);
        }
    }

    readonly property string statusText: {
        if (!connected) return "No conectado";
        let parts = ["Conectado"];
        if (charge > -1) parts.push("Batería " + charge + " %" + (charging ? " (cargando)" : ""));
        return parts.join(" · ");
    }

    P5Support.DataSource {
        id: runner
        engine: "executable"
        onNewData: (source) => disconnectSource(source)
    }
    function run(command) {
        runner.connectSource(command);
        pane.done();
    }

    QtDialogs.FileDialog {
        id: fileDialog
        title: "Elegí los archivos para enviar al celular"
        fileMode: QtDialogs.FileDialog.OpenFiles
        onAccepted: if (pane.share) pane.share.shareUrls(selectedFiles)
    }

    // ---------------------------------------------------------- header
    RowLayout {
        Layout.fillWidth: true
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
                level: 4
                text: pane.connected ? pane.shownName : "Mi celular"
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            PC3.Label {
                text: pane.statusText
                opacity: 0.7
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
        }
    }

    // ---------------------------------------------------- not connected
    ColumnLayout {
        visible: !pane.connected
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: Kirigami.Units.largeSpacing
        Item { Layout.fillHeight: true }
        PC3.Label {
            text: "Conectá tu celular para ver su pantalla, tus fotos y tus notificaciones desde la computadora."
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
        PC3.Button {
            text: "Conectar mi celular"
            icon.name: "smartphone"
            Layout.alignment: Qt.AlignHCenter
            onClicked: pane.run("nandi-celular")
        }
        Item { Layout.fillHeight: true }
    }

    // -------------------------------------------------------- connected
    GridLayout {
        visible: pane.connected
        columns: 2
        rowSpacing: Kirigami.Units.smallSpacing
        columnSpacing: Kirigami.Units.smallSpacing
        Layout.fillWidth: true

        component Tile: PC3.Button {
            display: PC3.AbstractButton.TextUnderIcon
            icon.width: Kirigami.Units.iconSizes.medium
            icon.height: Kirigami.Units.iconSizes.medium
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 4
        }
        Tile { text: "Ver y manejar"; icon.name: "video-display"; onClicked: pane.run("nandi-celular --screen") }
        Tile { text: "Fotos"; icon.name: "folder-pictures"; onClicked: pane.run("nandi-celular --photos") }
        Tile {
            text: "Enviar archivos"
            icon.name: "document-send"
            enabled: pane.share !== null
            onClicked: { pane.done(); fileDialog.open(); }
        }
        Tile { text: "Mensajes"; icon.name: "mail-message"; onClicked: pane.run("kdeconnect-sms --device " + pane.deviceId) }
    }

    Kirigami.Heading {
        visible: pane.connected
        level: 5
        text: notifications.count > 0 ? "Notificaciones" : "Sin notificaciones nuevas"
        opacity: notifications.count > 0 ? 1 : 0.6
    }

    ListView {
        visible: pane.connected
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: Kirigami.Units.smallSpacing
        model: KDEConnect.NotificationsModel {
            id: notifications
            deviceId: pane.deviceId
        }
        delegate: RowLayout {
            id: note
            required property var model
            width: ListView.view.width
            spacing: Kirigami.Units.smallSpacing
            Kirigami.Icon {
                source: note.model.appIcon
                fallback: "preferences-desktop-notification"
                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
                Layout.alignment: Qt.AlignTop
            }
            ColumnLayout {
                spacing: 0
                Layout.fillWidth: true
                PC3.Label {
                    // KDE Connect sends HTML entities (&quot;): StyledText decodes them
                    textFormat: Text.StyledText
                    text: note.model.appName + (note.model.title ? " · " + note.model.title : "")
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                PC3.Label {
                    textFormat: Text.StyledText
                    text: note.model.notitext
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    opacity: 0.8
                    Layout.fillWidth: true
                }
            }
            PC3.ToolButton {
                visible: note.model.dismissable
                icon.name: "window-close"
                Layout.alignment: Qt.AlignTop
                onClicked: note.model.dbusInterface.dismiss()
            }
        }
    }

    PC3.Button {
        text: "Abrir Mi celular"
        icon.name: "smartphone"
        Layout.alignment: Qt.AlignRight
        onClicked: pane.run("nandi-celular")
    }
}
