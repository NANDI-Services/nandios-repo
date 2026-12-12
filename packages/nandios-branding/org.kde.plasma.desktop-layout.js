// NandiOS default desktop: Breeze's default panel, with the NANDI isotipo as
// the start button, the NandiOS wallpaper, Windows-like pinned apps and start
// menu favorites. Desktop icons are placed by nandios-desktop-icons.
// The panel: Plasma's default one, but with the NandiOS start menu (phone
// inside, like Windows 11) and without the virtual desktop pager.
var widgetTypes = (typeof knownWidgetTypes !== "undefined") ? knownWidgetTypes : [];
if (widgetTypes.indexOf("org.nandios.startmenu") >= 0) {
    var panel = new Panel;
    panel.height = 2 * Math.ceil(gridUnit * 2.5 / 2);
    panel.addWidget("org.nandios.startmenu");
    panel.addWidget("org.kde.plasma.icontasks");
    panel.addWidget("org.kde.plasma.marginsseparator");
    panel.addWidget("org.kde.plasma.systemtray");
    panel.addWidget("org.kde.plasma.digitalclock");
    panel.addWidget("org.kde.plasma.showdesktop");
} else {
    loadTemplate("org.kde.plasma.desktop.defaultPanel");
}

var desktopsArray = desktopsForActivity(currentActivity());
for (var j = 0; j < desktopsArray.length; j++) {
    desktopsArray[j].wallpaperPlugin = 'org.kde.image';
    desktopsArray[j].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktopsArray[j].writeConfig("Image", "file:///usr/share/wallpapers/NandiOS/");
    // Desktop icons in a column on the left, like Windows
    desktopsArray[j].currentConfigGroup = ["General"];
    desktopsArray[j].writeConfig("arrangement", 1);
}

// Pinned to the taskbar, like Windows: Files, browser, store, mail, Word,
// Excel, PDF, from the office suite chosen in the installer (LibreOffice or
// the Craft apps). Apps that are not installed are simply not shown.
var pinned = [
    "preferred://filemanager",
    "applications:com.google.Chrome.desktop",
    "applications:nandios-tienda.desktop",
    "applications:io.github.billsecond.mailcraft.desktop",
    "applications:ai.storyteller.wordcraft.desktop",
    "applications:ai.storyteller.gridcraft.desktop",
    "applications:ai.storyteller.pdfcraft.desktop",
    "applications:libreoffice-writer.desktop",
    "applications:libreoffice-calc.desktop"
];

// Start menu favorites: the everyday apps, with Mi celular in plain sight.
var favorites = [
    "applications:com.google.Chrome.desktop",
    "applications:org.kde.dolphin.desktop",
    "applications:nandios-equipo.desktop",
    "applications:nandi-celular.desktop",
    "applications:nandios-tienda.desktop",
    "applications:io.github.billsecond.mailcraft.desktop",
    "applications:ai.storyteller.wordcraft.desktop",
    "applications:ai.storyteller.gridcraft.desktop",
    "applications:ai.storyteller.deckcraft.desktop",
    "applications:ai.storyteller.pdfcraft.desktop",
    "applications:libreoffice-writer.desktop",
    "applications:libreoffice-calc.desktop",
    "applications:libreoffice-impress.desktop",
    "applications:nandi-welcome.desktop",
    "applications:systemsettings.desktop"
];

// Only apps that are installed: a missing one would show as a blank icon.
// Chrome usually arrives a few minutes later (Flatpak, first boot);
// nandios-desktop-setup pins it then.
function installed(list) {
    var out = [];
    for (var k = 0; k < list.length; k++) {
        var id = list[k].replace("applications:", "");
        if (list[k].indexOf("applications:") !== 0 || applicationExists(id)) {
            out.push(list[k]);
        }
    }
    return out;
}
pinned = installed(pinned);
favorites = installed(favorites);

var launchers = ["org.nandios.startmenu", "org.kde.plasma.kickoff", "org.kde.plasma.kicker", "org.kde.plasma.kickerdash"];
var tasks = ["org.kde.plasma.icontasks", "org.kde.plasma.taskmanager"];
var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    var widgets = allPanels[i].widgets();
    for (var w = 0; w < widgets.length; w++) {
        if (launchers.indexOf(widgets[w].type) >= 0) {
            widgets[w].currentConfigGroup = ["General"];
            widgets[w].writeConfig("icon", "nandios-logo");
            // Kickoff imports this list into its favorites on first start.
            widgets[w].writeConfig("favorites", favorites);
            widgets[w].writeConfig("favoritesPortedToKAstats", "false");
        }
        if (tasks.indexOf(widgets[w].type) >= 0) {
            widgets[w].currentConfigGroup = ["General"];
            widgets[w].writeConfig("launchers", pinned);
        }
    }
}
