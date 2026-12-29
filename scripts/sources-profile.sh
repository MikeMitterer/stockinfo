#!/usr/bin/env bash
#------------------------------------------------------------------------------
# sources-profile.sh — zwischen der Online-Kette und dem YAML-Plugin umschalten
#
# Die App liest ihre Quellen aus `sources.yaml` **neben der Datenbank**
# (`app/container.py:sources_path`) — nicht aus einer eigenen Einstellung. Wer
# das Plugin wechseln will, tauscht also diese eine Datei und startet neu.
# Genau das tut dieses Script, samt Sicherung einer eigenen Fassung.
#
# Zwei Profile aus den Betriebsvorlagen unter examples/:
#
#   online  Die Online-Kette (OpenFIGI, Yahoo, justETF, yfinance) mit
#           `yaml-file` als **letztem** Glied. Online gewinnt bei
#           Überschneidung; die Datei liefert nur, wo die Kette nichts hat.
#   yaml    Nur `yaml-file` — alle fünf Rollen aus einer Datei, ohne Netz.
#
# local schreibt neben die lokale Datenbank. Docker verwendet standardmäßig
# das benannte Volume von `make up`; mit --data-dir einen Host-Mount.
# sources.yaml enthält in allen Fällen nur den Dateinamen:
# Die App löst ihn relativ zu sources.yaml auf. Eigene Dateien von außerhalb
# werden in dieses Verzeichnis kopiert, ohne vorhandene Daten zu überschreiben.
#
# Die Fachdaten für `yaml-file` liegen im **Datenverzeichnis**, nicht im Repo:
# `assets-fallback.yaml` für online, `assets-standalone.yaml` für yaml.
# Fehlende Dateien werden einmalig aus examples/ kopiert. Vorhandene
# Fachdaten werden nicht überschrieben; sources.yaml wird vor dem Wechsel gesichert.
#
# Verwendung:
#   ./scripts/sources-profile.sh --show
#   ./scripts/sources-profile.sh --yaml
#   ./scripts/sources-profile.sh --online --target docker
#   ./scripts/sources-profile.sh --yaml --target docker --data-dir /mnt/user/appdata/stockinfo
#
# Optionen:
#   -o | --online          Auf die Online-Kette umschalten
#   -y | --yaml            Auf das YAML-Plugin umschalten
#   -t | --target TARGET   local (Vorgabe) oder docker
#   -a | --assets FILE     Fachdatendatei für `yaml-file`
#   -d | --data-dir DIR    Datenverzeichnis (bei Docker der Host-Mount)
#   -v | --volume NAME     Benanntes Docker-Volume (Vorgabe: stockinfo-data)
#   -s | --show            Aktives Profil zeigen — Datei und laufender Server
#   -i | --info            Einstellungen anzeigen
#   -h | --help            Diese Hilfe anzeigen
#------------------------------------------------------------------------------
set -uo pipefail

BASH_LIBS="${BASH_LIBS:-$(bashlib-path 2>/dev/null || true)}"
CLI_LIBS="${CLI_LIBS:-$(BASH_ENV='' clilib-path 2>/dev/null || true)}"

# Das Script steht in der Unraid-Anleitung fuer Nutzer; BashLib und CLITheme
# haben sie meist nicht installiert. Ohne beide laeuft es mit einfachen Farben
# weiter. Aus BashLib kommen die Palette (colors.lib.sh) und logFileStatus
# (tools.lib.sh); tools.lib.sh bindet usageLine aus cli.lib.sh von CLITheme
# ein und bricht ohne CLITheme ab, deshalb gilt der Weg nur mit beiden.
if [[ -r "${BASH_LIBS}/colors.lib.sh" && -r "${BASH_LIBS}/tools.lib.sh" && -r "${CLI_LIBS}/cli.lib.sh" ]]; then
    # shellcheck source=/dev/null
    if [[ "${__COLORS_LIB__:=""}" == "" ]]; then . "${BASH_LIBS}/colors.lib.sh"; fi
    # shellcheck source=/dev/null
    if [[ "${__TOOLS_LIB__:=""}"  == "" ]]; then . "${BASH_LIBS}/tools.lib.sh";  fi
else
    RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
    BLUE='\033[0;34m'; LIGHT_BLUE='\033[1;34m'; NC='\033[0m'

    # Ersatz fuer usageLine aus CLITheme: Option und Beschreibung in Spalten.
    #
    # Params:
    #   $1 - Option(en), z.B. "-s | --show"
    #   $2 - Beschreibung
    usageLine() {
        local _OPTIONS="$1"
        _OPTIONS="${_OPTIONS%"${_OPTIONS##*[![:space:]]}"}"
        printf '       %-22s %b\n' "${_OPTIONS}" "$2"
    }

    # Ersatz fuer logFileStatus aus BashLib: Bezeichnung, Pfad und ob er existiert.
    #
    # Params:
    #   $1 - Bezeichnung
    #   $2 - Datei oder Verzeichnis
    logFileStatus() {
        local _MARK="${RED}✗${NC}"
        [[ -e "$2" ]] && _MARK="${GREEN}✓${NC}"
        printf '    %-30s %b %s\n' "$1" "${_MARK}" "$2"
    }
fi

# Meldet einen Abbruch: ✗ mit dem Grund, zuletzt der nächste Befehl.
#
# Pfade im Befehl gehören durch `quoted`, damit er kopierbar bleibt.
#
# Params:
#   $1 - Grund
#   $2 - Was der Befehl tut, z.B. "Schreibrechte prüfen"
#   $3 - Nächster Befehl
#   $4 - Meldung des gescheiterten Werkzeugs (optional)
printFailure() {
    printf '  %b✗%b %s\n' "${RED}" "${NC}" "$1" >&2
    [[ -z "${4:-}" ]] || printf '      %s\n' "$4" >&2
    printf '      %s: %b%s%b\n' "$2" "${GREEN}" "$3" "${NC}" >&2
}

quoted() {
    printf '%q' "$1"
}

readonly APPNAME="${0##*/}"
PROJECT_ROOT="$(cd "$(dirname "$0")/.." 2>/dev/null && pwd)" || {
    printFailure "Das Projektverzeichnis über $0 ist nicht lesbar" "Ansehen" "ls -ld $(quoted "$(dirname "$0")")"
    exit 1
}
readonly PROJECT_ROOT

# Wo die App im **Entwicklungsstand** ihre Quellen sucht: neben der Datenbank.
# Steht `DATABASE_PATH` in der Umgebung, gilt sie auch hier — sonst die Vorgabe
# aus `app/config.py`.
LOCAL_DATA_DIR="$(dirname "${DATABASE_PATH:-${PROJECT_ROOT}/data/stockinfo.db}")"

# Der Host-Pfad, den das Beispiel in `docker/build.sh` auf `/data` mappt.
readonly DEFAULT_DOCKER_DATA_DIR="/mnt/user/appdata/stockinfo"
readonly DEFAULT_DOCKER_VOLUME="stockinfo-data"
# Das Image stellt Python für den kurzlebigen Volume-Helfer bereit. Es muss
# lokal vorliegen; ein Profilwechsel lädt kein Image aus einer Registry.
readonly DOCKER_IMAGE="${STOCKINFO_IMAGE:-mangolila/stockinfo:latest}"

# Wie das Volume **im Container** heißt (`docker/Dockerfile`: `VOLUME ["/data"]`).
readonly CONTAINER_DATA_DIR="/data"
readonly CONTAINER_NAME="${STOCKINFO_CONTAINER:-stockinfo}"


# Wie die Fachdaten im Datenverzeichnis heißen. **Sie gehören neben die
# Datenbank**, nicht ins Repo: Sie sind Betriebsdaten, überleben ein Update und
# sind im Container derselbe Pfad wie hier.
ASSETS_NAME=""

# Vorlagen werden nach der Profilwahl festgelegt.
SAMPLE_ASSETS=""
SAMPLE_SOURCES=""

# **Kein YAML-Schlüssel.** `profile:` ist in `sources.yaml` bereits vergeben —
# dort benennt er ein Paket. Die Marke steht deshalb im Kommentar; sie sagt
# nur, welches der beiden Profile dieses Script zuletzt geschrieben hat.
readonly PROFILE_MARK="# stockinfo-profile:"

readonly ROLES="resolvers etf_meta quotes daily fx"

TARGET="local"
DOCKER_DATA_DIR="${DEFAULT_DOCKER_DATA_DIR}"
DOCKER_VOLUME="${STOCKINFO_VOLUME:-${DEFAULT_DOCKER_VOLUME}}"
ACTION=""
DATA_DIR=""
VOLUME_OPTION=""

# Leer, bis `--assets` etwas anderes sagt. Die Vorgabe steht erst fest, wenn
# das Ziel geparst ist — sie hängt am Datenverzeichnis, und das unterscheidet
# sich zwischen `local` und `docker`.
ASSETS_FILE=""

usage() {
    echo
    echo "Usage: ${APPNAME} [ options ]"
    echo
    echo -e "    ${BLUE}# Umschalten --------------------------------------------------------${NC}"
    usageLine "-o | --online       " "Online-Kette, ${YELLOW}yaml-file${NC} als letztes Glied"
    usageLine "-y | --yaml         " "Nur ${YELLOW}yaml-file${NC} — fünf Rollen aus einer Datei"
    usageLine "-t | --target TARGET" "${YELLOW}local${NC} (Vorgabe) oder ${YELLOW}docker${NC}"
    usageLine "-a | --assets FILE  " "Eigene Fachdatei (sonst assets-fallback.yaml / assets-standalone.yaml)"
    usageLine "-d | --data-dir DIR " "Datenverzeichnis; bei Docker der Host-Mount"
    usageLine "-v | --volume NAME  " "Benanntes Docker-Volume (Vorgabe: stockinfo-data)"
    echo
    echo -e "    ${BLUE}# Auskunft ----------------------------------------------------------${NC}"
    usageLine "-s | --show         " "Aktives Profil — Datei und laufender Server"
    usageLine "-i | --info         " "Einstellungen anzeigen"
    usageLine "-h | --help         " "Diese Hilfe anzeigen"
    echo
    echo -e "${LIGHT_BLUE}Hints:${NC}"
    echo -e "    Umschalten:    ${GREEN}${APPNAME} --yaml${NC}"
    echo -e "    Zurück:        ${GREEN}${APPNAME} --online${NC}"
    echo -e "    Docker-Volume: ${GREEN}${APPNAME} --yaml --target docker${NC}"
    echo -e "    Host-Mount:    ${GREEN}${APPNAME} --yaml --target docker --data-dir /mnt/user/appdata/stockinfo${NC}"
    echo -e "    Nachsehen:     ${GREEN}${APPNAME} --show${NC}"
    echo
    echo -e "    Die Kette wird beim ${RED}Start${NC} gelesen — Umschalten allein wirkt nicht."
    echo -e "    Danach lokal ${GREEN}make dev-down && make dev-up${NC}; Docker beim nächsten Start."
    echo -e "    Falls Docker schon läuft: ${GREEN}docker restart ${CONTAINER_NAME}${NC}."
    echo -e "    Docker: ${YELLOW}--volume${NC} für make up; ${YELLOW}--data-dir${NC} für einen Host-Mount. Keine Migration."
    echo
}

# Das Verzeichnis, in das `sources.yaml` geschrieben wird — je Ziel ein anderes.
configDir() {
    if [[ "${TARGET}" == "docker" ]]; then echo "${DOCKER_DATA_DIR}"; else echo "${LOCAL_DATA_DIR}"; fi
}

usesNamedVolume() {
    [[ "${TARGET}" == "docker" && -z "${DATA_DIR}" ]]
}

configFile() {
    echo "$(configDir)/sources.yaml"
}

# Der eigene Aufruf für dasselbe Ziel, zum Kopieren in einer Fehlermeldung.
#
# Params:
#   $1 - Aktion: online, yaml oder show
ownCommand() {
    local _COMMAND
    _COMMAND="$(quoted "$0") --$1"
    [[ "${TARGET}" != "docker" ]] || _COMMAND+=" --target docker"
    [[ -z "${DATA_DIR}" ]] || _COMMAND+=" --data-dir $(quoted "${DATA_DIR}")"
    [[ -z "${VOLUME_OPTION}" ]] || _COMMAND+=" --volume $(quoted "${DOCKER_VOLUME}")"
    echo "${_COMMAND}"
}

# Derselbe Wechsel mit einer umbenannten Kopie der eigenen Fachdatei.
renamedAssetsCommand() {
    local -r _COPY="$(dirname "${ASSETS_FILE}")/neu-$(basename "${ASSETS_FILE}")"
    echo "cp $(quoted "${ASSETS_FILE}") $(quoted "${_COPY}") && $(ownCommand "${ACTION}") --assets $(quoted "${_COPY}")"
}

# Meldet einen gescheiterten Docker-Aufruf; der Befehl richtet sich nach der Ursache.
#
# Params:
#   $1 - Grund
#   $2 - Fehlerausgabe von Docker oder des Volume-Helfers
printDockerFailure() {
    case "$2" in
        *asset_collision*)
            printFailure "$1: Dort liegt schon eine andere Datei namens $(basename "${ASSETS_FILE}")" \
                "Unter anderem Namen übernehmen" "$(renamedAssetsCommand)" ;;
        *[Nn]"o such image"*)
            printFailure "$1: Das Image ${DOCKER_IMAGE} fehlt auf diesem Rechner" \
                "Holen" "docker pull $(quoted "${DOCKER_IMAGE}")" ;;
        *)
            printFailure "$1" "Prüfen, ob Docker läuft" "docker info" "$2" ;;
    esac
}

showInfo() {
    echo
    logFileStatus "Projekt-Root: " "${PROJECT_ROOT}"
    if usesNamedVolume; then
        echo -e "    ${YELLOW}Volume${NC} = ${BLUE}${DOCKER_VOLUME}${NC} → ${BLUE}${CONTAINER_DATA_DIR}${NC}"
        echo -e "    ${YELLOW}Image ${NC} = ${BLUE}${DOCKER_IMAGE}${NC}"
        echo -e "    ${YELLOW}Quelle${NC} = ${BLUE}${DOCKER_VOLUME}:${CONTAINER_DATA_DIR}/sources.yaml${NC}"
    else
        logFileStatus "sources.yaml: " "$(configFile)"
        logFileStatus "Fallback:    " "$(configDir)/assets-fallback.yaml"
        logFileStatus "Standalone:  " "$(configDir)/assets-standalone.yaml"
    fi
    if [[ -n "${ASSETS_FILE}" && "${ASSETS_IS_DEFAULT}" != true ]]; then
        logFileStatus "Eigene Datei: " "${ASSETS_FILE}"
    fi
    echo -e "    ${YELLOW}Ziel  ${NC} = ${BLUE}${TARGET}${NC}"
    if [[ "${TARGET}" == "docker" && -n "${DATA_DIR}" ]]; then
        echo -e "    ${YELLOW}Mount ${NC} = ${BLUE}${DOCKER_DATA_DIR}${NC} → ${BLUE}${CONTAINER_DATA_DIR}${NC}"
    fi
    [[ "${TARGET}" != "docker" ]] || echo -e "    ${YELLOW}Cont. ${NC} = ${BLUE}${CONTAINER_NAME}${NC}"
    echo -e "    ${YELLOW}Port  ${NC} = ${BLUE}${SERVER_PORT:-${NO_SERVER_PORT}}${NC}"
    echo
}

# Sichert eine vorhandene Konfiguration, bevor sie überschrieben wird.
#
# Auch generierte Dateien können nachträglich bearbeitet worden sein.
# Jede bisherige Fassung bekommt deshalb eine eigene Sicherung.
#
# Returns:
#   0 wenn nichts zu sichern war oder die Sicherung steht, 1 bei Schreibfehler
backupConfig() {
    local -r _FILE="$(configFile)"
    [[ -f "${_FILE}" ]] || return 0
    local _BACKUP _ERROR
    if ! _BACKUP="$(mktemp "${_FILE}.bak.XXXXXX" 2>&1)"; then
        printFailure "Nicht umgeschaltet: sources.yaml ließ sich nicht sichern" \
            "Schreibrechte prüfen" "ls -ld $(quoted "$(configDir)")" "${_BACKUP}"
        return 1
    fi
    if ! _ERROR="$(cp "${_FILE}" "${_BACKUP}" 2>&1)"; then
        rm -f "${_BACKUP}"
        printFailure "Nicht umgeschaltet: sources.yaml ließ sich nicht sichern" \
            "Rechte und Größe ansehen" "ls -l $(quoted "${_FILE}")" "${_ERROR}"
        return 1
    fi
    echo -e "  ${BLUE}ℹ${NC} bisherige Fassung gesichert → ${_BACKUP}"
    return 0
}

# Legt fehlende Fachdaten aus der passenden Betriebsvorlage an.
#
# Wer `--assets` angibt, meint eine bestimmte Datei; fehlt sie, ist das ein
# Fehler und kein Anlass, ihm eine andere unterzuschieben.
#
# **Kopie, kein Symlink.** Ein Link ins Repo zeigt im Container ins Leere — dort
# ist nur `/data` gemountet, und `_tickets/…` gibt es nicht. Dazu gehören diese
# Zeilen dem Betreiber: Er ändert Kurse und Papiere darin, und ein Link würde
# ihn eine eingecheckte Beispieldatei bearbeiten lassen.
#
# Returns:
#   0 wenn die Datei danach existiert, 1 sonst
seedDefaultAssets() {
    [[ "${ASSETS_IS_DEFAULT}" == true ]] || return 0
    [[ -f "${ASSETS_FILE}" ]] && return 0

    local _ERROR
    if ! _ERROR="$(cp "${SAMPLE_ASSETS}" "${ASSETS_FILE}" 2>&1)"; then
        printFailure "Nicht umgeschaltet: Fachdaten konnten nicht angelegt werden: ${ASSETS_FILE}" \
            "Rechte prüfen" "ls -ld $(quoted "${SAMPLE_ASSETS}") $(quoted "$(configDir)")" "${_ERROR}"
        return 1
    fi
    echo -e "  ${BLUE}ℹ${NC} Fachdaten angelegt aus ${BLUE}$(basename "${SAMPLE_ASSETS}")${NC} → ${ASSETS_FILE}"
    echo -e "      Ab jetzt deine Datei — sie wird nicht mehr überschrieben."
    return 0
}

# Legt Fachdaten neben sources.yaml und gibt den relativen Dateinamen aus.
# Vorhandene Dateien dürfen nur identisch sein; abweichende werden abgewiesen.
#
# Returns:
#   0 und den Dateinamen auf stdout, 1 bei Kopierfehler oder Kollision
placeAssets() {
    local -r _TARGET_FILE="$(configDir)/$(basename "${ASSETS_FILE}")"
    local _ERROR
    if [[ "${ASSETS_FILE}" != "${_TARGET_FILE}" ]]; then
        if [[ -e "${_TARGET_FILE}" ]]; then
            cmp -s "${ASSETS_FILE}" "${_TARGET_FILE}" || {
                printFailure "Nicht umgeschaltet: ${_TARGET_FILE} hat anderen Inhalt und wird nicht überschrieben" \
                    "Unter anderem Namen übernehmen" "$(renamedAssetsCommand)"
                return 1
            }
        elif ! _ERROR="$(cp "${ASSETS_FILE}" "${_TARGET_FILE}" 2>&1)"; then
            printFailure "Nicht umgeschaltet: Fachdaten ließen sich nicht nach $(configDir) kopieren" \
                "Rechte prüfen" "ls -ld $(quoted "${ASSETS_FILE}") $(quoted "$(configDir)")" "${_ERROR}"
            return 1
        fi
    fi
    basename "${ASSETS_FILE}"
    return 0
}

# Übernimmt die versionierte Vorlage und ersetzt nur den Fachdateipfad.
# YAML-Einfachquotierung schützt auch Leerzeichen, Doppelpunkte und Apostrophe.
#
# Params:
#   $1 - Pfad zu den Fachdaten, wie ihn die App sieht
#
# Returns:
#   0 wenn geschrieben, 1 sonst; den Abbruch meldet der Aufrufer
writeProfile() {
    local -r _ASSETS_PATH="$1"
    local _QUOTED_PATH _TEMP_FILE
    _QUOTED_PATH="$(printf '%s' "${_ASSETS_PATH}" | sed "s/'/''/g")" || return 1
    _TEMP_FILE="$(mktemp "$(configFile).tmp.XXXXXX")" || return 1
    if {
        printf '%s %s\n' "${PROFILE_MARK}" "${ACTION}"
        STOCKINFO_ASSET_PATH="${_QUOTED_PATH}" awk '
            /^    path:/ { print "    path: " sprintf("%c", 39) ENVIRON["STOCKINFO_ASSET_PATH"] sprintf("%c", 39); next }
            { print }
        ' "${SAMPLE_SOURCES}"
    } > "${_TEMP_FILE}" && mv "${_TEMP_FILE}" "$(configFile)"; then
        return 0
    fi
    rm -f "${_TEMP_FILE}"
    return 1
}

# Prüft, ob geschrieben werden kann. Meldet die Ursache, nicht nur ein Nein.
#
# Returns:
#   0 wenn Verzeichnis und Fachdaten da sind, 1 sonst
requireWritableTarget() {
    if [[ ! -d "$(configDir)" ]]; then
        if [[ "${TARGET}" == "docker" ]]; then
            printFailure "$(configDir) gibt es nicht; dieser Host-Pfad wird auf ${CONTAINER_DATA_DIR} gemappt" \
                "Pfad des Containers ansehen" "docker inspect --format '{{json .Mounts}}' $(quoted "${CONTAINER_NAME}")"
        elif [[ -n "${DATA_DIR}" ]]; then
            printFailure "$(configDir) gibt es nicht" "Anlegen" "mkdir -p $(quoted "$(configDir)")"
        else
            printFailure "$(configDir) gibt es nicht; dort liegt nach dem ersten Start auch die Datenbank" \
                "Erst starten, dann umschalten" "make dev-up"
        fi
        return 1
    fi
    seedDefaultAssets && requireAssetsFile
}

# Prüft, ob die Fachdaten da sind; ohne sie antwortet `yaml-file` auf nichts.
# Hießen sie wie die Konfiguration, überschriebe der Wechsel sie sofort wieder.
requireAssetsFile() {
    if [[ ! -f "${ASSETS_FILE}" ]]; then
        printFailure "Nicht umgeschaltet: Fachdaten fehlen: ${ASSETS_FILE}" \
            "Mit der mitgelieferten Vorlage umschalten" "$(ownCommand "${ACTION}")"
        return 1
    fi
    if [[ "$(basename "${ASSETS_FILE}")" == "sources.yaml" ]]; then
        printFailure "Nicht umgeschaltet: sources.yaml ist der Name der Konfiguration, nicht der Fachdaten" \
            "Unter anderem Namen übernehmen" "$(renamedAssetsCommand)"
        return 1
    fi
}

# Nennt den Neustart, der das Umschalten wirksam macht — je Ziel einen anderen.
showRestartHint() {
    if [[ "${TARGET}" == "docker" ]]; then
        echo -e "  ${BLUE}ℹ${NC} Wirksam wird es beim nächsten Containerstart."
        echo -e "      Falls er schon läuft: ${GREEN}docker restart ${CONTAINER_NAME}${NC}"
        echo -e "      Dieses Script startet nichts neu — es weiß nicht, wem der Container gehört."
    else
        echo -e "  ${BLUE}ℹ${NC} Wirksam wird es beim Start: ${GREEN}make dev-down && make dev-up${NC}"
        echo -e "      ${YELLOW}--reload${NC} sieht diese Datei nicht; sie wird nur beim Start gelesen."
    fi
}

# Schaltet auf ein Profil um.
#
# Params:
#   $1 - "online" oder "yaml"
#
# Returns:
#   0 wenn geschrieben, 1 sonst
switchTo() {
    local -r _PROFILE="$1"
    if usesNamedVolume; then
        switchNamedVolume "${_PROFILE}"
        return $?
    fi
    requireWritableTarget || return 1

    local _ASSETS_PATH _ERROR
    _ASSETS_PATH="$(placeAssets)" || return 1

    backupConfig || return 1
    if ! _ERROR="$(writeProfile "${_ASSETS_PATH}" 2>&1)"; then
        printFailure "Nicht umgeschaltet: Schreiben fehlgeschlagen: $(configFile)" \
            "Schreibrechte prüfen" "ls -ld $(quoted "$(configDir)")" "${_ERROR}"
        return 1
    fi

    echo
    echo -e "  ${GREEN}✓${NC} Profil ${YELLOW}${_PROFILE}${NC} geschrieben → ${BLUE}$(configFile)${NC}"
    echo -e "      Fachdaten relativ zu sources.yaml: ${YELLOW}${_ASSETS_PATH}${NC}"
    showFileProfile
    showRestartHint
    echo
    return 0
}

# Generiert das bekannte Profil auf dem Host und überträgt es über das
# vorhandene StockInfo-Image in das benannte Volume. Kein App-Start und kein
# Zugriff auf Docker-Desktops interne Volume-Pfade.
switchNamedVolume() {
    local -r _PROFILE="$1"
    local _STAGING_DIR _ASSET_NAME _ASSET_KIND _ASSET_SOURCE _ERROR
    if [[ "${ASSETS_IS_DEFAULT}" == true ]]; then
        _ASSET_NAME="${ASSETS_NAME}"
        _ASSET_KIND="default"
        _ASSET_SOURCE="${SAMPLE_ASSETS}"
    else
        requireAssetsFile || return 1
        _ASSET_NAME="$(basename "${ASSETS_FILE}")"
        _ASSET_KIND="custom"
        _ASSET_SOURCE="${ASSETS_FILE}"
    fi

    if ! _STAGING_DIR="$(mktemp -d "${TMPDIR:-/tmp}/stockinfo-profile.XXXXXX" 2>&1)"; then
        printFailure "Nicht umgeschaltet: kein temporäres Verzeichnis" \
            "Schreibrechte prüfen" "ls -ld $(quoted "${TMPDIR:-/tmp}")" "${_STAGING_DIR}"
        return 1
    fi
    # Die Subshell begrenzt das vorübergehende Datenverzeichnis auf diesen Schritt.
    if ! _ERROR="$( {
        cp "${_ASSET_SOURCE}" "${_STAGING_DIR}/${_ASSET_NAME}" \
            && DOCKER_DATA_DIR="${_STAGING_DIR}" && writeProfile "${_ASSET_NAME}"
    } 2>&1)"; then
        rm -f "${_STAGING_DIR}/${_ASSET_NAME}"
        rmdir "${_STAGING_DIR}"
        printFailure "Nicht umgeschaltet: Quellenprofil konnte nicht vorbereitet werden" \
            "Rechte prüfen" "ls -ld $(quoted "${_ASSET_SOURCE}") $(quoted "${SAMPLE_SOURCES}")" "${_ERROR}"
        return 1
    fi

    # Nur die Fehlerausgabe wird aufgefangen; was der Helfer meldet, bleibt sichtbar.
    local _RESULT=0
    { _ERROR="$(docker run --rm --pull=never \
        --mount "type=volume,src=${DOCKER_VOLUME},dst=${CONTAINER_DATA_DIR}" \
        --mount "type=bind,src=${_STAGING_DIR},dst=/input,readonly" \
        --mount "type=bind,src=${PROJECT_ROOT}/scripts/sources-profile-volume.py,dst=/profile-volume.py,readonly" \
        --entrypoint python "${DOCKER_IMAGE}" \
        /profile-volume.py install /input "${CONTAINER_DATA_DIR}" "${_ASSET_NAME}" "${_ASSET_KIND}" \
        2>&1 >&3)" || _RESULT=$?; } 3>&1
    rm -f "${_STAGING_DIR}/sources.yaml" "${_STAGING_DIR}/${_ASSET_NAME}"
    rmdir "${_STAGING_DIR}"
    if [[ ${_RESULT} -ne 0 ]]; then
        printDockerFailure "Quellenprofil im Docker-Volume ${DOCKER_VOLUME} nicht geändert" "${_ERROR}"
        return "${_RESULT}"
    fi
    [[ -z "${_ERROR}" ]] || printf '%s\n' "${_ERROR}" >&2

    echo
    echo -e "  ${GREEN}✓${NC} Profil ${YELLOW}${_PROFILE}${NC} geschrieben → ${BLUE}${DOCKER_VOLUME}:${CONTAINER_DATA_DIR}/sources.yaml${NC}"
    echo -e "      Fachdaten relativ zu sources.yaml: ${YELLOW}${_ASSET_NAME}${NC}"
    showRestartHint
    echo
}

# Zeigt, was in der Datei steht — Rolle für Rolle.
#
# Gelesen wird mit `awk`, nicht mit einem YAML-Parser: Das Script soll auch auf
# einem Unraid-Host laufen, auf dem es weder `.venv` noch `python3` gibt.
showFileProfile() {
    local -r _FILE="${1:-$(configFile)}"
    local -r _DISPLAY_FILE="${2:-${_FILE}}"
    if [[ ! -f "${_FILE}" ]]; then
        echo -e "      Datei:  ${YELLOW}keine — die App läuft mit ihren Vorgaben${NC}"
        return 0
    fi

    local -r _MARK="$(sed -n "s|^${PROFILE_MARK} ||p" "${_FILE}" | head -1)"
    echo -e "      Datei:  ${YELLOW}${_MARK:-eigene Fassung}${NC} (${_DISPLAY_FILE})"
    awk -v roles="${ROLES}" '
        BEGIN { split(roles, wanted, " ") }
        /^    path:/ { printf "        Fachdaten  %s\n", substr($0, 11) }
        {
            for (index_ in wanted) {
                role = wanted[index_]
                if ($0 ~ "^" role ":") {
                    line = $0
                    sub("^" role ": *", "", line)
                    printf "        %-10s %s\n", role, line
                }
            }
        }
    ' "${_FILE}"
}

# Zeigt, was der **laufende** Server tut.
#
# Das ist die einzige Aussage, die zählt, solange er läuft: Die Datei kann
# längst umgeschaltet sein — gelesen wird sie beim Start.
showLiveProfile() {
    local _ANSWER
    if [[ -z "${BASE_URL}" ]]; then
        echo -e "      Server: ${YELLOW}Port ${NO_SERVER_PORT}${NC}"
        return 0
    fi
    _ANSWER="$(curl -s --max-time 3 "${BASE_URL}/sources" 2>/dev/null)"
    if [[ -z "${_ANSWER}" ]]; then
        echo -e "      Server: ${YELLOW}antwortet nicht auf ${BASE_URL}${NC}"
        return 0
    fi

    echo -e "      Server: ${GREEN}${BASE_URL}${NC}"
    # `/sources` liefert eine flache Liste; die Reihenfolge je Rolle ist die
    # Rangfolge. `tr` und `awk` reichen dafür — siehe showFileProfile.
    echo "${_ANSWER}" \
        | tr '{' '\n' \
        | awk -F'"' -v roles="${ROLES}" '/"name"/ && /"role"/ {
              name = ""; role = ""
              for (field = 1; field < NF; field++) {
                  if ($field == "name")  name = $(field + 2)
                  if ($field == "role")  role = $(field + 2)
              }
              if (role != "") chains[role] = chains[role] (chains[role] ? ", " : "") name
          }
          END {
              count = split(roles, order, " ")
              for (position = 1; position <= count; position++)
                  printf "        %-10s %s\n", order[position], (chains[order[position]] ? chains[order[position]] : "—")
          }'
}

showProfile() {
    local _RESULT=0
    echo
    if usesNamedVolume; then
        showNamedVolumeFile || _RESULT=$?
    else
        showFileProfile
    fi
    echo
    showLiveProfile
    echo
    return "${_RESULT}"
}

showNamedVolumeFile() {
    local _INSPECT_ERROR
    if ! _INSPECT_ERROR="$(docker volume inspect "${DOCKER_VOLUME}" 2>&1)"; then
        # Docker schreibt die Meldung je nach Fassung groß oder klein.
        if [[ "${_INSPECT_ERROR}" == *[Nn]"o such volume"* ]]; then
            echo -e "      Datei:  ${YELLOW}kein Docker-Volume ${DOCKER_VOLUME} vorhanden${NC}"
            return 0
        fi
        printDockerFailure "Docker-Volume ${DOCKER_VOLUME} konnte nicht geprüft werden" "${_INSPECT_ERROR}"
        return 1
    fi
    local _TEMP_FILE _ERROR _RESULT=0
    if ! _TEMP_FILE="$(mktemp "${TMPDIR:-/tmp}/stockinfo-sources-show.XXXXXX" 2>&1)"; then
        printFailure "Quellenprofil nicht gelesen: keine temporäre Datei" \
            "Schreibrechte prüfen" "ls -ld $(quoted "${TMPDIR:-/tmp}")" "${_TEMP_FILE}"
        return 1
    fi
    _ERROR="$(docker run --rm --pull=never \
        --mount "type=volume,src=${DOCKER_VOLUME},dst=${CONTAINER_DATA_DIR},readonly" \
        --mount "type=bind,src=${PROJECT_ROOT}/scripts/sources-profile-volume.py,dst=/profile-volume.py,readonly" \
        --entrypoint python "${DOCKER_IMAGE}" \
        /profile-volume.py read "${CONTAINER_DATA_DIR}" 2>&1 > "${_TEMP_FILE}")" || _RESULT=$?
    if [[ ${_RESULT} -eq 0 ]]; then
        showFileProfile "${_TEMP_FILE}" "${DOCKER_VOLUME}:${CONTAINER_DATA_DIR}/sources.yaml"
    elif [[ ${_RESULT} -eq 3 && "${_ERROR}" == config_missing ]]; then
        echo -e "      Datei:  ${YELLOW}keine — die App läuft mit ihren Vorgaben${NC}"
        _RESULT=0
    else
        printDockerFailure "Docker-Volume ${DOCKER_VOLUME} konnte nicht gelesen werden" "${_ERROR}"
    fi
    rm -f "${_TEMP_FILE}"
    return "${_RESULT}"
}

# Macht aus einem relativen einen absoluten Pfad, ohne die Datei zu öffnen.
#
# Params:
#   $1 - Pfad, relativ oder absolut
absolutePath() {
    local -r _PATH="$1"
    if [[ "${_PATH}" == /* ]]; then
        printf '%s\n' "${_PATH}"
    else
        printf '%s/%s\n' "${PWD}" "${_PATH}"
    fi
}

#------------------------------------------------------------------------------
# Options
#

if [[ $# -eq 0 ]]; then
    usage
    exit 0
fi

# Bricht wegen eines falschen Aufrufs ab.
#
# Params:
#   $1 - Grund
#   $2 - Richtiger Aufruf ohne den Skriptnamen (Vorgabe: --help)
exitOnUsage() {
    local _HINT="Zum Beispiel"
    [[ -n "${2:-}" ]] || _HINT="Optionen ansehen"
    printFailure "$1" "${_HINT}" "$(quoted "$0") ${2:---help}"
    exit 1
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -o|--online) ACTION="online" ;;
        -y|--yaml)   ACTION="yaml"   ;;
        -s|--show)   ACTION="show"   ;;
        -i|--info)   ACTION="info"   ;;
        -h|--help)   usage; exit 0   ;;
        -t|--target)
            shift
            [[ $# -gt 0 ]] || exitOnUsage "--target braucht local oder docker" "--show --target docker"
            case "$1" in
                local|docker) TARGET="$1" ;;
                *) exitOnUsage "Unbekanntes Ziel '$1', erlaubt sind local und docker" "--show --target docker" ;;
            esac
            ;;
        -a|--assets)
            shift
            [[ $# -gt 0 ]] || exitOnUsage "--assets braucht eine Datei" "--yaml --assets examples/assets-standalone.yaml"
            ASSETS_FILE="$(absolutePath "$1")"
            ;;
        -d|--data-dir)
            shift
            [[ $# -gt 0 ]] || exitOnUsage "--data-dir braucht ein Verzeichnis" "--show --target docker --data-dir ${DEFAULT_DOCKER_DATA_DIR}"
            DATA_DIR="$1"
            ;;
        -v|--volume)
            shift
            [[ $# -gt 0 ]] || exitOnUsage "--volume braucht einen Namen" "--show --target docker --volume ${DEFAULT_DOCKER_VOLUME}"
            DOCKER_VOLUME="$1"
            VOLUME_OPTION="true"
            ;;
        *) exitOnUsage "Unbekannte Option: $1" ;;
    esac
    shift
done

if [[ -n "${VOLUME_OPTION}" ]]; then
    if [[ "${TARGET}" != "docker" || -n "${DATA_DIR}" ]]; then
        exitOnUsage "--volume gilt nur für Docker ohne --data-dir" "--show --target docker --volume $(quoted "${DOCKER_VOLUME}")"
    fi
fi
if [[ ! "${DOCKER_VOLUME}" =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]]; then
    exitOnUsage "Ungültiger Docker-Volume-Name: ${DOCKER_VOLUME} (erlaubt: Buchstaben, Ziffern, _ . -)" \
        "--show --target docker --volume ${DEFAULT_DOCKER_VOLUME}"
fi
[[ -n "${ACTION}" ]] || exitOnUsage "Es fehlt, was geschehen soll: --online, --yaml, --show oder --info"

# **Die Vorgabe steht erst hier fest.** Sie liegt im Datenverzeichnis, und
# welches das ist, entscheidet `--target` — das oben noch nicht geparst war.
ASSETS_IS_DEFAULT=false
if [[ -n "${DATA_DIR}" ]]; then
    if [[ "${TARGET}" == "docker" ]]; then
        DOCKER_DATA_DIR="${DATA_DIR}"
    else
        LOCAL_DATA_DIR="${DATA_DIR}"
    fi
fi
LOCAL_DATA_DIR="$(absolutePath "${LOCAL_DATA_DIR}")"
DOCKER_DATA_DIR="$(absolutePath "${DOCKER_DATA_DIR}")"

# Der Port des laufenden Servers, nur für die Lebendabfrage; auch er hängt an
# `--target`. Im Container ist es der Host-Port PORT von `make up`. Lokal ist es
# der Dev-Server von `make dev-up`; seinen Port nennt dev-ports aus ProjectTools
# (`backend` in Procfile.dev), zuerst das aus .tools/ dieses Checkouts. Ohne
# dev-ports bleibt er unbekannt, und die Lebendabfrage nennt den Grund.
readonly NO_SERVER_PORT="unbekannt (dev-ports fehlt: make setup)"
if [[ "${TARGET}" == "docker" ]]; then
    SERVER_PORT="${PORT:-8000}"
else
    SERVER_PORT="$(cd "${PROJECT_ROOT}" && PATH="${PROJECT_ROOT}/.tools/bin:${PATH}" \
        dev-ports --port-of backend 2>/dev/null | grep -xE '[0-9]+')" || SERVER_PORT=""
fi
readonly SERVER_PORT
readonly BASE_URL="${SERVER_PORT:+http://127.0.0.1:${SERVER_PORT}}"
case "${ACTION}" in
    online) ASSETS_NAME="assets-fallback.yaml"; SAMPLE_SOURCES="${PROJECT_ROOT}/examples/sources-fallback.yaml" ;;
    yaml) ASSETS_NAME="assets-standalone.yaml"; SAMPLE_SOURCES="${PROJECT_ROOT}/examples/sources-standalone.yaml" ;;
esac
SAMPLE_ASSETS="${PROJECT_ROOT}/examples/${ASSETS_NAME}"
if [[ -z "${ASSETS_FILE}" && -n "${ASSETS_NAME}" ]]; then
    ASSETS_FILE="$(configDir)/${ASSETS_NAME}"
    ASSETS_IS_DEFAULT=true
fi
readonly ASSETS_FILE ASSETS_IS_DEFAULT

case "${ACTION}" in
    online|yaml) switchTo "${ACTION}" || exit 1 ;;
    show)        showProfile ;;
    info)        showInfo ;;
esac
