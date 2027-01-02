<h1 align="center">ZTM Varsovia para Home Assistant</h1>

<p align="center">
  🇬🇧 <a href="README.md">English</a> · 🇵🇱 <a href="README.pl.md">Polski</a> · 🇺🇦 <a href="README.uk.md">Українська</a> · 🇷🇺 <a href="README.ru.md">Русский</a> · 🇩🇪 <a href="README.de.md">Deutsch</a> · 🇪🇸 <strong>Español</strong> · 🇫🇷 <a href="README.fr.md">Français</a> · 🇮🇹 <a href="README.it.md">Italiano</a>
</p>

<p align="center"><strong>¿Te da tiempo a llegar a la parada? Consulta las salidas, los retrasos y la ubicación de los vehículos de Varsovia en tu panel de Home Assistant.</strong></p>

![Panel de salidas y tarjetas de dos tamaños con datos de ejemplo](docs/images/board-es.png)

<p align="center"><a href="#-primeros-pasos"><strong>Primeros pasos</strong></a> &nbsp;·&nbsp; <a href="#-funciones"><strong>Funciones</strong></a> &nbsp;·&nbsp; <a href="#-en-tu-panel"><strong>En tu panel</strong></a> &nbsp;·&nbsp; <a href="#-actualizar-desde-la-versión-12"><strong>Actualizar desde la versión 1.2</strong></a> &nbsp;·&nbsp; <a href="#-guías-en-inglés"><strong>Guías en inglés</strong></a></p>

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/releases"><img src="https://img.shields.io/github/v/release/solarssk/ztm_warsaw?include_prereleases&label=release&color=066fd1" alt="release"></a>
  &nbsp;
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Default-41BDF5" alt="HACS Default"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.1+">
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/github/license/solarssk/ztm_warsaw" alt="License: MIT"></a>
</p>

> Esta guía corresponde a la versión 2.x. ¿Sigues con la 1.x? [Ver la guía de la versión 1.2](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.es.md)

## 🚀 Primeros pasos

1. Instala **Warsaw Public Transport** desde Marketplace o HACS y reinicia Home Assistant.
2. Ve a **Ajustes → Dispositivos y servicios → Añadir integración** y elige **Transporte público de Varsovia**.
3. Busca una parada o estación, elige el punto de subida y la línea y añade la tarjeta **ZTM Warsaw** a tu panel. No necesitas una clave de API ni YAML.

## ✨ Funciones

| Función | Qué puedes hacer |
| --- | --- |
| 🚋 **Transporte urbano** | Combina salidas de autobús, tranvía y metro de varias paradas en un solo panel. |
| 🚆 **Trenes** | Elige una estación de SKM, Koleje Mazowieckie (R y RE) o WKD. Las previsiones dependen del trayecto. |
| 🚶 **Tiempo a pie** | Indica cuánto tardas en llegar a cada parada para ocultar las salidas a las que ya no llegas. |
| 🔔 **Automatizaciones** | Usa el calendario para recibir un aviso ocho minutos antes de la salida programada. |

**Cobertura:** autobuses, tranvías y metro de WTP, además de SKM, Koleje Mazowieckie y WKD. [Transitous](https://transitous.org/) proporciona horarios y previsiones disponibles. Con el GPS activado, [Zbiorkom](https://zbiorkom.live/) proporciona las posiciones de los vehículos y los servicios que tienen asignados. Si faltan posiciones, la integración puede usar datos recientes de [mkuran.pl](https://mkuran.pl/gtfs/). Si fallan las dos fuentes de GPS, la integración comprueba si hay un aviso de mantenimiento en el [portal de datos de Varsovia](https://dane.um.warszawa.pl/). [Redes, restricciones de búsqueda y disponibilidad de datos](docs/wiki/03-Data-Coverage.md) (en inglés).

Con las previsiones activadas, la tarjeta visible envía a Zbiorkom la zona de la parada y su identificador cuando Transitous no ofrece una previsión para un autobús o tranvía. También lo hace si el panel incluye una salida de autobús nocturno de Varsovia que no se ha cancelado, aunque Transitous ya ofrezca una previsión. En ambos casos, el GPS puede estar desactivado. Con el GPS activado, la integración envía a Zbiorkom la zona y el identificador de la parada en torno a la hora de salida de los autobuses nocturnos, incluso con el panel cerrado.

## 📱 En tu panel

La **tarjeta pequeña** ocupa una fila y la **grande**, dos. El **panel de salidas** permite comparar hasta 20 salidas, filtrar por destino, fijar la altura e incluir los viajes de mañana.

El panel, las dos tarjetas y los detalles del viaje dan prioridad a las previsiones de Transitous. Si falta la previsión de un autobús o tranvía, se tienen en cuenta los retrasos o las cancelaciones que Zbiorkom confirme para ese viaje. El enlace a la fuente solo aparece en los detalles del viaje.

## 🕘 Detalles de la salida

![Autobús 101 con símbolo de silla de ruedas y mapa, tren S1 con retraso y salidas nocturnas](docs/images/trips-es.jpg)

*Datos de ejemplo* · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [VersaTiles](https://versatiles.org/)

A la izquierda, el símbolo junto a la parada indica que, según el horario, esta salida del **101** es accesible en silla de ruedas. La ausencia del símbolo no descarta que lo sea. Con las previsiones en tiempo real activadas, puedes ocultar el símbolo en el editor de la tarjeta.

Toca **S1** para ver cómo un retraso de cinco minutos cambia la salida de las **08:21 a las 08:26**. Puedes mostrar hasta cinco salidas posteriores. El panel nocturno distingue la última salida de hoy de las primeras de mañana.

## 📍 Ubicación de los vehículos

El **punto verde** indica que se prevé una salida puntual. La **chincheta** aparece cuando una posición GPS reciente coincide con el trayecto. Activa los marcadores y los sensores de distancia por separado en los ajustes de la línea. KM y WKD ofrecen previsiones para algunos trenes sin mostrar su ubicación en el mapa.

## 🔄 Actualizar desde la versión 1.2

Haz una copia de seguridad de Home Assistant antes de actualizar. Se conservan las paradas, los tiempos a pie y los identificadores de las entidades. La actualización borra la clave de la API municipal de las entradas migradas. Puede quedar en copias de seguridad antiguas y en entradas omitidas, por ejemplo, si estaban desactivadas o no se pudieron agrupar por línea. Si se te pide, vuelve a elegir el mismo punto de subida. Para volver a la versión 1.x, restaura la copia.

## 🩺 Solución de problemas

¿Sigue apareciendo la tarjeta antigua? Elimina la copia instalada por separado de los recursos del panel y recarga la página. Si no hay previsión, consulta el horario programado.

## 📚 Guías en inglés

- [Instalación y actualización](docs/wiki/01-Installation.md)
- [Añadir una parada o estación](docs/wiki/02-Configuration.md)
- [Eliminar una parada, una línea o la integración](docs/wiki/02-Configuration.md#removal)
- [Entender los sensores](docs/wiki/04-Concepts.md)
- [Configurar tarjetas y avisos](docs/wiki/05-Examples.md)
- [Revisar el GPS y los datos que faltan](docs/wiki/06-Troubleshooting.md)
- [2.x](docs/wiki/Home.md) · [Wiki](https://github.com/solarssk/ztm_warsaw/wiki) · [CHANGELOG](CHANGELOG.md)

## 🧑‍💻 Colaboración y seguridad

Puedes proponer ideas, informar de errores o enviar pull requests. Encontrarás las pautas de colaboración en [CONTRIBUTING.md](CONTRIBUTING.md). Para comunicar vulnerabilidades, sigue las instrucciones de [SECURITY.md](SECURITY.md).

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml"><img src="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  &nbsp;
  <a href="https://codecov.io/gh/solarssk/ztm_warsaw"><img src="https://codecov.io/gh/solarssk/ztm_warsaw/graph/badge.svg" alt="Codecov"></a>
  &nbsp;
  <a href="https://sonarcloud.io/summary/new_code?id=solarssk_ztm_warsaw"><img src="https://sonarcloud.io/api/project_badges/measure?project=solarssk_ztm_warsaw&metric=alert_status" alt="Quality Gate Status"></a>
  &nbsp;
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/solarssk/ztm_warsaw"><img src="https://api.securityscorecards.dev/projects/github.com/solarssk/ztm_warsaw/badge" alt="OpenSSF Scorecard"></a>
</p>

## 🙌 Datos y agradecimientos

**Fuentes de datos** · [Transitous](https://transitous.org/sources/) · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [mkuran.pl](https://mkuran.pl/gtfs/) · [Zbiorkom](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/)

¡Gracias, Dominik, por crear [Zbiorkom](https://zbiorkom.live/) y compartir los datos! Antes de salir de casa, los pasajeros pueden consultar en Home Assistant por dónde va su autobús y si está previsto que llegue a tiempo.

<details>
<summary>Historia del proyecto y agradecimientos de la versión 1.x</summary>

Datos: la ciudad de Varsovia (**Miasto Stołeczne Warszawa**) y la Autoridad de Transporte Público de Varsovia (**Zarząd Transportu Miejskiego**, ZTM), a través del portal de datos abiertos de la ciudad ([dane.um.warszawa.pl](https://dane.um.warszawa.pl)), bajo la licencia [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/deed.es).

He diseñado el concepto, las funciones, la estructura y la conexión con la API pública de la ciudad de Varsovia. No soy desarrollador profesional de Python, pero mis conocimientos básicos me han permitido planificar el funcionamiento del proyecto.

He utilizado ChatGPT como apoyo para la sintaxis, la depuración y los detalles de implementación. Las decisiones sobre el diseño y el funcionamiento del proyecto las he tomado yo.

Gracias a [@peetereczek](https://github.com/peetereczek/ztm), cuyo proyecto anterior me sirvió de inspiración. Esta integración se ha creado desde cero como un proyecto independiente.

Te invito a participar en el desarrollo del proyecto con ideas, informes de errores y propuestas de mejora.

</details>

### 📈 Evolución de las instalaciones

[![Instalaciones registradas](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.ztm_warsaw.total&label=Instalaciones%20registradas&color=066fd1&logo=homeassistant&logoColor=white&cacheSeconds=21600)](https://analytics.home-assistant.io/custom_integrations.json)

![Instalaciones de ZTM Warsaw registradas cada día en Home Assistant](https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg)

[Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) solo cuenta las instalaciones que comparten estadísticas de uso de las integraciones. Varias personas pueden usar una misma instalación. El gráfico se actualiza a diario.

[Datos diarios](https://github.com/solarssk/ztm_warsaw/blob/docs/installation-stats/history.json)

## 📄 Licencia

El código y la documentación del proyecto se publican bajo la [licencia MIT](LICENSE). Los datos y el acceso a las API tienen [condiciones propias](NOTICE.md). Si creas tu propia tarjeta o mapa, deja el enlace [Data: zbiorkom.live](https://zbiorkom.live/) visible junto a los datos de Zbiorkom.
