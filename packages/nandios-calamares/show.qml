/* NandiOS installer slideshow: shown while the system is being installed. */
import QtQuick 2.5
import calamares.slideshow 1.0

Presentation {
    id: presentation

    function nextSlide() { presentation.goToNextSlide(); }

    Timer {
        id: advanceTimer
        interval: 9000
        running: presentation.activatedInCalamares
        repeat: true
        onTriggered: nextSlide()
    }

    Image {
        anchors.fill: parent
        source: "slide-bg.jpg"
        fillMode: Image.PreserveAspectCrop
        // The bull sits on the right of the picture: when the window is
        // narrower than the image, crop the empty grid on the left, never
        // the horns.
        horizontalAlignment: Image.AlignRight
        z: -1
    }

    component NandiSlide: Slide {
        property string heading
        property string body
        Column {
            anchors.left: parent.left
            anchors.leftMargin: parent.width * 0.07
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width * 0.46
            spacing: 18
            Rectangle { width: 6; height: 56; color: "#C18E3A" }
            Text {
                text: heading
                color: "#FFFFFF"
                font.pixelSize: 30
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
                width: parent.width
            }
            Text {
                text: body
                color: "#A0AEC0"
                font.pixelSize: 17
                lineHeight: 1.4
                wrapMode: Text.WordWrap
                width: parent.width
            }
        }
    }

    NandiSlide {
        heading: "Bienvenido a NandiOS"
        body: "Un sistema pensado para usar, no para configurar. Todo lo que necesitás viene listo desde el primer arranque."
    }
    NandiSlide {
        heading: "Tus apps, en un solo lugar"
        body: "UniGetUI instala y actualiza programas de los repositorios de NandiOS y de Flathub, sin usar la terminal."
    }
    NandiSlide {
        heading: "Tu oficina, a tu elección"
        body: "Documentos, planillas, presentaciones y PDF con el paquete de oficina que elegiste. Tus archivos de Word, Excel y PowerPoint se abren con doble clic."
    }
    NandiSlide {
        heading: "Siempre al día, siempre seguro"
        body: "Las actualizaciones llegan firmadas. Antes de cada una se guarda una instantánea del sistema, para volver atrás si algo sale mal."
    }
}
