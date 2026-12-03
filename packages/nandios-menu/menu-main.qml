/*
 * NandiOS start menu, Windows 11 style: search on top, pinned apps in a grid,
 * recommended (recent apps and files), all apps by letter, the user and the
 * power button at the bottom, and the phone (Mi celular) on the right, in the
 * same popup.
 *
 * Built only with the models Plasma's own launchers use
 * (org.kde.plasma.private.kicker); see docs/18-menu-inicio.md.
 */
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtQml

import org.kde.coreaddons as KCoreAddons
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.plasmoid
import org.kde.plasma.private.kicker as Kicker

PlasmoidItem {
    id: menu

    Plasmoid.icon: Plasmoid.configuration.icon || "nandios-logo"
    toolTipMainText: "Inicio"
    toolTipSubText: ""

    // ---------------------------------------------------------- models
    readonly property Kicker.RootModel rootModel: Kicker.RootModel {
        autoPopulate: false
        appletInterface: menu
        appNameFormat: 0               // name only
        flat: true
        sorted: true
        showSeparators: false
        showRootSeparator: false
        showTopLevelItems: true
        showAllApps: true
        showAllAppsCategorized: false
        showRecentApps: false
        showRecentDocs: false
        showPowerSession: false
        showFavoritesPlaceholder: true

        Component.onCompleted: {
            favoritesModel.initForClient("org.nandios.startmenu.favorites.instance-" + Plasmoid.id);
            if (!Plasmoid.configuration.favoritesPortedToKAstats) {
                if (favoritesModel.count < 1)
                    favoritesModel.portOldFavorites(Plasmoid.configuration.favorites);
                Plasmoid.configuration.favoritesPortedToKAstats = true;
            }
            // The store moved from UniGetUI to Discover ("Tienda de apps"):
            // swap the pinned tile once, in the same place.
            if (!Plasmoid.configuration.storeSwapped) {
                const oldStore = "applications:unigetui.desktop";
                const newStore = "applications:nandios-tienda.desktop";
                if (favoritesModel.isFavorite(oldStore) && !favoritesModel.isFavorite(newStore)) {
                    let at = 0;
                    const ids = favoritesModel.favorites || [];
                    for (let i = 0; i < ids.length; i++)
                        if (ids[i] === oldStore) at = i;
                    favoritesModel.addFavorite(newStore, at);
                    favoritesModel.removeFavorite(oldStore);
                }
                Plasmoid.configuration.storeSwapped = true;
            }
            refresh();
        }
    }

    // Row 0 of the root model is the favorites placeholder; row 1, all apps.
    property int allAppsRow: 1
    readonly property var allAppsModel: rootModel.modelForRow(allAppsRow)
    Connections {
        target: menu.rootModel
        function onRefreshed() { menu.allAppsRowChanged(); }   // re-evaluate modelForRow
    }

    readonly property Kicker.RunnerModel runnerModel: Kicker.RunnerModel {
        appletInterface: menu
        mergeResults: true
        favoritesModel: menu.rootModel.favoritesModel
    }

    Kicker.RecentUsageModel {
        id: recentModel
        favoritesModel: menu.rootModel.favoritesModel
    }

    Kicker.SystemModel {
        id: systemModel
        favoritesModel: menu.rootModel.systemFavoritesModel
    }

    KCoreAddons.KUser { id: kuser }

    function launch(model, index) {
        if (model && model.trigger)
            model.trigger(index, "", null);
        menu.expanded = false;
    }

    // ------------------------------------------------- start button
    compactRepresentation: MouseArea {
        id: button
        hoverEnabled: true
        onClicked: menu.expanded = !menu.expanded
        Kirigami.Icon {
            anchors.fill: parent
            source: Plasmoid.icon
            active: button.containsMouse || menu.expanded
        }
    }

    Component.onCompleted: Plasmoid.activationTogglesExpanded = true

    // ------------------------------------------------------- the menu
    fullRepresentation: Item {
        id: full
        Layout.preferredWidth: Kirigami.Units.gridUnit * 50
        Layout.preferredHeight: Kirigami.Units.gridUnit * 34
        Layout.minimumWidth: Kirigami.Units.gridUnit * 44
        Layout.minimumHeight: Kirigami.Units.gridUnit * 28

        property bool showAll: false
        readonly property bool searching: search.text.length > 0

        Connections {
            target: menu
            function onExpandedChanged() {
                if (menu.expanded) {
                    search.text = "";
                    full.showAll = false;
                    menu.rootModel.refresh();
                    search.forceActiveFocus();
                }
            }
        }

        // Pin / unpin from the right-click menu
        property string pinTarget: ""
        PlasmaExtras.Menu {
            id: pinMenu
            PlasmaExtras.MenuItem {
                text: menu.rootModel.favoritesModel.isFavorite(full.pinTarget) ? "Quitar de Inicio" : "Fijar en Inicio"
                icon: menu.rootModel.favoritesModel.isFavorite(full.pinTarget) ? "window-unpin" : "window-pin"
                onClicked: {
                    const fav = menu.rootModel.favoritesModel;
                    if (fav.isFavorite(full.pinTarget)) fav.removeFavorite(full.pinTarget);
                    else fav.addFavorite(full.pinTarget, fav.count);
                }
            }
        }
        function askPin(item, favoriteId) {
            if (!favoriteId) return;
            pinTarget = favoriteId;
            pinMenu.visualParent = item;
            pinMenu.openRelative();
        }

        RowLayout {
            anchors.fill: parent
            spacing: 0

            // ===================================== left: Windows 11 menu
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: Kirigami.Units.largeSpacing
                spacing: Kirigami.Units.largeSpacing

                PC3.TextField {
                    id: search
                    Layout.fillWidth: true
                    placeholderText: "Buscá apps, configuración y archivos"
                    onTextChanged: menu.runnerModel.query = text
                    Keys.onReturnPressed: {
                        const m = menu.runnerModel.count > 0 ? menu.runnerModel.modelForRow(0) : null;
                        if (m && m.count > 0) menu.launch(m, 0);
                    }
                    Keys.onEscapePressed: menu.expanded = false
                }

                StackLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    currentIndex: full.searching ? 2 : (full.showAll ? 1 : 0)

                    // ---- Pinned + Recommended
                    ColumnLayout {
                        spacing: Kirigami.Units.smallSpacing

                        RowLayout {
                            Layout.fillWidth: true
                            Kirigami.Heading { level: 4; text: "Fijadas"; Layout.fillWidth: true }
                            PC3.ToolButton {
                                text: "Todas las aplicaciones"
                                icon.name: "go-next"
                                LayoutMirroring.enabled: true   // icon after the text, like Windows
                                onClicked: full.showAll = true
                            }
                        }

                        GridView {
                            id: pinned
                            Layout.fillWidth: true
                            Layout.preferredHeight: cellHeight * 3
                            clip: true
                            interactive: contentHeight > height
                            cellWidth: Math.floor(width / 6)
                            cellHeight: Kirigami.Units.gridUnit * 5
                            model: menu.rootModel.favoritesModel
                            delegate: PC3.ItemDelegate {
                                id: tile
                                required property int index
                                required property var model
                                width: pinned.cellWidth
                                height: pinned.cellHeight
                                contentItem: ColumnLayout {
                                    spacing: Kirigami.Units.smallSpacing
                                    Kirigami.Icon {
                                        source: tile.model.decoration
                                        Layout.preferredWidth: Kirigami.Units.iconSizes.large
                                        Layout.preferredHeight: Kirigami.Units.iconSizes.large
                                        Layout.alignment: Qt.AlignHCenter
                                    }
                                    PC3.Label {     // one line, "…" if long, like Windows
                                        text: tile.model.display
                                        horizontalAlignment: Text.AlignHCenter
                                        elide: Text.ElideRight
                                        wrapMode: Text.NoWrap
                                        Layout.fillWidth: true
                                    }
                                }
                                onClicked: menu.launch(pinned.model, index)
                                TapHandler {
                                    acceptedButtons: Qt.RightButton
                                    onTapped: full.askPin(tile, tile.model.favoriteId)
                                }
                            }
                        }

                        Kirigami.Heading {
                            level: 4
                            text: "Recomendado"
                            Layout.topMargin: Kirigami.Units.largeSpacing
                        }
                        PC3.Label {
                            visible: recentModel.count === 0
                            text: "Las apps y los archivos que uses van a aparecer acá."
                            opacity: 0.6
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        GridView {
                            id: recent
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            interactive: false
                            cellWidth: Math.floor(width / 2)
                            cellHeight: Kirigami.Units.gridUnit * 3
                            model: recentModel
                            delegate: PC3.ItemDelegate {
                                id: rec
                                required property int index
                                required property var model
                                width: recent.cellWidth
                                height: recent.cellHeight
                                visible: y + height <= recent.height     // no half rows
                                contentItem: RowLayout {
                                    spacing: Kirigami.Units.largeSpacing
                                    Kirigami.Icon {
                                        source: rec.model.decoration
                                        Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                                        Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                                    }
                                    ColumnLayout {
                                        spacing: 0
                                        Layout.fillWidth: true
                                        PC3.Label { text: rec.model.display; elide: Text.ElideRight; Layout.fillWidth: true }
                                        PC3.Label {
                                            text: rec.model.description || ""
                                            visible: text.length > 0
                                            opacity: 0.7
                                            font: Kirigami.Theme.smallFont
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                    }
                                }
                                onClicked: menu.launch(recentModel, index)
                            }
                        }
                    }

                    // ---- All apps, by letter
                    ColumnLayout {
                        spacing: Kirigami.Units.smallSpacing
                        RowLayout {
                            Layout.fillWidth: true
                            Kirigami.Heading { level: 4; text: "Todas las aplicaciones"; Layout.fillWidth: true }
                            PC3.ToolButton {
                                text: "Volver"
                                icon.name: "go-previous"
                                onClicked: full.showAll = false
                            }
                        }
                        PC3.ScrollView {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            ListView {
                                id: allApps
                                model: menu.allAppsModel
                                clip: true
                                section.property: "group"
                                section.criteria: ViewSection.FullString
                                section.delegate: Kirigami.Heading {
                                    required property string section
                                    level: 5
                                    text: section
                                    color: Kirigami.Theme.highlightColor
                                    leftPadding: Kirigami.Units.largeSpacing
                                    topPadding: Kirigami.Units.smallSpacing
                                }
                                delegate: PC3.ItemDelegate {
                                    id: app
                                    required property int index
                                    required property var model
                                    width: ListView.view.width
                                    contentItem: RowLayout {
                                        spacing: Kirigami.Units.largeSpacing
                                        Kirigami.Icon {
                                            source: app.model.decoration
                                            Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                                            Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                                        }
                                        PC3.Label { text: app.model.display; elide: Text.ElideRight; Layout.fillWidth: true }
                                    }
                                    onClicked: menu.launch(menu.allAppsModel, index)
                                    TapHandler {
                                        acceptedButtons: Qt.RightButton
                                        onTapped: full.askPin(app, app.model.favoriteId)
                                    }
                                }
                            }
                        }
                    }

                    // ---- Search results
                    PC3.ScrollView {
                        ListView {
                            id: results
                            model: menu.runnerModel.count > 0 ? menu.runnerModel.modelForRow(0) : null
                            clip: true
                            delegate: PC3.ItemDelegate {
                                id: hit
                                required property int index
                                required property var model
                                width: ListView.view.width
                                highlighted: index === 0
                                contentItem: RowLayout {
                                    spacing: Kirigami.Units.largeSpacing
                                    Kirigami.Icon {
                                        source: hit.model.decoration
                                        Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                                        Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                                    }
                                    ColumnLayout {
                                        spacing: 0
                                        Layout.fillWidth: true
                                        PC3.Label { text: hit.model.display; elide: Text.ElideRight; Layout.fillWidth: true }
                                        PC3.Label {
                                            text: hit.model.description || ""
                                            visible: text.length > 0
                                            opacity: 0.7
                                            font: Kirigami.Theme.smallFont
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                    }
                                }
                                onClicked: menu.launch(results.model, index)
                            }
                        }
                    }
                }

                // ---- user and power, like the bottom bar of Windows 11
                Kirigami.Separator { Layout.fillWidth: true }
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Icon {
                        source: kuser.faceIconUrl.toString() !== "" ? kuser.faceIconUrl : "user-identity"
                        Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                        Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                    }
                    PC3.Label {
                        text: kuser.fullName || kuser.loginName
                        Layout.fillWidth: true
                    }
                    PC3.ToolButton {
                        id: powerButton
                        icon.name: "system-shutdown"
                        text: "Apagar"
                        display: PC3.AbstractButton.IconOnly
                        PC3.ToolTip.text: "Apagar, reiniciar o suspender"
                        PC3.ToolTip.visible: hovered
                        onClicked: powerMenu.openRelative()
                    }
                    PlasmaExtras.Menu {
                        id: powerMenu
                        visualParent: powerButton
                    }
                    Instantiator {
                        model: systemModel
                        delegate: PlasmaExtras.MenuItem {
                            required property int index
                            required property var model
                            text: model.display
                            icon: model.decoration
                            onClicked: { systemModel.trigger(index, "", null); menu.expanded = false; }
                        }
                        onObjectAdded: (index, object) => powerMenu.addMenuItem(object)
                        onObjectRemoved: (index, object) => powerMenu.removeMenuItem(object)
                    }
                }
            }

            Kirigami.Separator { Layout.fillHeight: true }

            // ===================================== right: the phone
            PhonePane {
                // a layout fills by default: keep the phone column fixed
                Layout.fillWidth: false
                Layout.preferredWidth: Kirigami.Units.gridUnit * 16
                Layout.maximumWidth: Kirigami.Units.gridUnit * 16
                Layout.fillHeight: true
                Layout.margins: Kirigami.Units.largeSpacing
                onDone: menu.expanded = false
            }
        }
    }
}
