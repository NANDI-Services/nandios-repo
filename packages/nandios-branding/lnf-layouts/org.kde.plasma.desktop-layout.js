// NandiOS default desktop: Breeze's default panel, with the NANDI isotipo as
// the start button and the NandiOS wallpaper.
loadTemplate("org.kde.plasma.desktop.defaultPanel")

var desktopsArray = desktopsForActivity(currentActivity());
for (var j = 0; j < desktopsArray.length; j++) {
    desktopsArray[j].wallpaperPlugin = 'org.kde.image';
    desktopsArray[j].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktopsArray[j].writeConfig("Image", "file:///usr/share/wallpapers/NandiOS/");
}

var launchers = ["org.kde.plasma.kickoff", "org.kde.plasma.kicker", "org.kde.plasma.kickerdash"];
var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    var widgets = allPanels[i].widgets();
    for (var w = 0; w < widgets.length; w++) {
        if (launchers.indexOf(widgets[w].type) >= 0) {
            widgets[w].currentConfigGroup = ["General"];
            widgets[w].writeConfig("icon", "nandios-logo");
        }
    }
}
